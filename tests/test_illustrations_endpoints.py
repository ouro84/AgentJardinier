"""Illustration routes and the `illustration` block of /inventory (zero network)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.illustrations import IllustrationService, IllustrationStore
from agentjardinier.inventory import load_inventory
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": "Bearer api-token-value"}
INVENTORY_YAML = """\
plants:
  - id: grand_pothos
    nom: Grand Pothos
    espece: Epipremnum aureum
    piece: climate.salon
    exigences: {froid: 13, chaud: 30, air_sec: 40, air_humide: 60}
    lumiere: moyen
    groupe: A
    arrosage: regulier
    saisonnalite: repos hivernal
"""


class NoopGenerator:
    def generate(self, prompt):  # never reached: the worker is not started
        return b"PNG"


def _build(clean_env, tmp_path, enabled=True):
    for key, value in {
        "HA_BASE_URL": "http://192.0.2.10:8123",
        "HA_TOKEN": "ha-token-value",
        "API_BEARER_TOKEN": "api-token-value",
        "OPENROUTER_API_KEY": "k1",
        "ZAI_API_KEY": "k2",
        "GOOGLE_API_KEY": "k3",
    }.items():
        clean_env.setenv(key, value)
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(INVENTORY_YAML, encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads((FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8"))
    store.save_cycle(
        datetime(2026, 1, 15, 10, 0, tzinfo=UTC),
        [HaState.model_validate(o) for o in [*airzone, weather]],
    )
    service = IllustrationService(
        IllustrationStore(tmp_path / "illustrations"), NoopGenerator() if enabled else None
    )
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(inventory_path),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        inventory_path=inventory_path,
        illustrations=service,
    )
    return TestClient(app), service


@pytest.fixture
def harness(clean_env, tmp_path):
    return _build(clean_env, tmp_path)


def test_inventory_exposes_the_styles_on_disk(harness):
    client, service = harness
    plant = client.get("/inventory", headers=HEADERS).json()["plants"][0]
    assert plant["illustration"] == {"cle": "epipremnum_aureum", "styles": []}
    service.store.write("epipremnum_aureum", "aquarelle", b"PNG")
    plant = client.get("/inventory", headers=HEADERS).json()["plants"][0]
    assert plant["illustration"]["styles"] == ["aquarelle"]


def test_image_route_needs_bearer_and_serves_png(harness):
    client, service = harness
    service.store.write("epipremnum_aureum", "photo", b"\x89PNGdata")
    assert client.get("/illustrations/epipremnum_aureum/photo").status_code == 401
    response = client.get("/illustrations/epipremnum_aureum/photo", headers=HEADERS)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == b"\x89PNGdata"


def test_missing_or_invalid_images_are_404(harness):
    client, _ = harness
    assert client.get("/illustrations/epipremnum_aureum/photo", headers=HEADERS).status_code == 404
    assert client.get("/illustrations/epipremnum_aureum/sepia", headers=HEADERS).status_code == 404
    assert client.get("/illustrations/..%2Fsecret/photo", headers=HEADERS).status_code == 404


def test_regenerate_drops_images_and_queues(harness):
    client, service = harness
    service.store.write("epipremnum_aureum", "photo", b"OLD")
    response = client.post("/illustrations/epipremnum_aureum/regenerate", headers=HEADERS)
    assert response.status_code == 202
    assert service.store.styles_of("epipremnum_aureum") == []
    assert service._queue.qsize() == 1


def test_regenerate_unknown_species_is_404(harness):
    client, _ = harness
    assert client.post("/illustrations/ficus_lyrata/regenerate", headers=HEADERS).status_code == 404


def test_adding_a_plant_queues_its_species(harness):
    client, service = harness
    response = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Monstera", "espece": "Monstera deliciosa", "piece": "climate.salon"},
    )
    assert response.status_code == 201
    assert service._queue.qsize() == 1


def test_regenerate_is_503_without_credentials(clean_env, tmp_path):
    client, _ = _build(clean_env, tmp_path, enabled=False)
    response = client.post("/illustrations/epipremnum_aureum/regenerate", headers=HEADERS)
    assert response.status_code == 503
