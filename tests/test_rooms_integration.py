"""Estimated rooms through the real surfaces: inventory validation, /inventory,
thresholds and alert wording (ADR 0013). Uses the shipped config/rooms.yaml."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agentjardinier import rooms
from agentjardinier.alerts import _etat_texte
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Plant, PlantRequirements, load_inventory
from agentjardinier.rooms import load_rooms
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": "Bearer api-token-value"}

INVENTORY_YAML = """\
plants:
  - id: basilic_cuisine
    nom: Basilic
    espece: Ocimum basilicum
    piece: cuisine
    exigences: {froid: 13, chaud: 30, air_sec: 40, air_humide: 70}
    lumiere: fort
    groupe: A
    arrosage: regulier
    saisonnalite: croissance
"""


@pytest.fixture(autouse=True)
def _reset_registry():
    yield
    rooms.configure(rooms.EMPTY)


def test_shipped_rooms_file_is_valid_and_covers_the_four_thermostats():
    registry = load_rooms(REPO_ROOT / "config" / "rooms.yaml")
    ids = {room.id for room in registry.rooms}
    assert {
        "climate.salon",
        "climate.bureau",
        "climate.ch_bastien",
        "climate.ch_parents",
    } <= ids
    assert {"cuisine", "cellier", "entree", "wc"} <= ids


def test_a_plant_can_live_in_an_estimated_room(tmp_path):
    rooms.configure(load_rooms(REPO_ROOT / "config" / "rooms.yaml"))
    path = tmp_path / "inventory.yaml"
    path.write_text(INVENTORY_YAML, encoding="utf-8")
    assert load_inventory(path).plants[0].piece == "cuisine"


def test_an_unknown_room_is_still_refused(tmp_path):
    rooms.configure(load_rooms(REPO_ROOT / "config" / "rooms.yaml"))
    path = tmp_path / "inventory.yaml"
    path.write_text(INVENTORY_YAML.replace("cuisine", "grenier"), encoding="utf-8")
    with pytest.raises(SystemExit):
        load_inventory(path)


def test_without_a_rooms_file_estimated_rooms_do_not_exist(tmp_path):
    path = tmp_path / "inventory.yaml"
    path.write_text(INVENTORY_YAML, encoding="utf-8")
    with pytest.raises(SystemExit):
        load_inventory(path)


@pytest.fixture
def client(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "k1")
    clean_env.setenv("ZAI_API_KEY", "k2")
    clean_env.setenv("GOOGLE_API_KEY", "k3")
    rooms.configure(load_rooms(REPO_ROOT / "config" / "rooms.yaml"))
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(INVENTORY_YAML, encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads(
        (FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8")
    )
    store.save_cycle(
        datetime(2026, 1, 15, 10, 0, tzinfo=UTC),
        [HaState.model_validate(obj) for obj in [*airzone, weather]],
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
    )
    return TestClient(app)


def test_inventory_lists_estimated_rooms_with_an_estimee_flag(client):
    body = client.get("/inventory", headers=HEADERS).json()
    by_id = {piece["entity_id"]: piece for piece in body["pieces"]}
    assert by_id["climate.salon"]["estimee"] is False
    cuisine = by_id["cuisine"]
    assert cuisine["estimee"] is True
    assert cuisine["label"] == "Cuisine"
    assert cuisine["measures"]["temperature"] is not None
    assert cuisine["measured"] is True


def test_a_plant_in_an_estimated_room_gets_the_room_climate(client):
    body = client.get("/inventory", headers=HEADERS).json()
    assert body["plants"][0]["piece"] == "cuisine"
    assert body["plants"][0]["resolved"]["froid"] == 13


def test_a_plant_can_be_created_in_an_estimated_room(client):
    response = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Menthe", "espece": "Mentha spicata", "piece": "entree"},
    )
    assert response.status_code == 201
    assert client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Fougère", "espece": "Nephrolepis exaltata", "piece": "grenier"},
    ).status_code == 422


def test_alert_text_says_estimated_for_an_estimated_room():
    plant = Plant(
        id="p",
        nom="Basilic",
        espece="Ocimum basilicum",
        piece="cuisine",
        exigences=PlantRequirements(),
    )
    resolved = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml").defaults
    estimee = _etat_texte(plant, "Cuisine", frozenset({"air_sec"}), 20.0, 30.0, resolved, True)
    mesuree = _etat_texte(plant, "Salon", frozenset({"air_sec"}), 20.0, 30.0, resolved)
    assert "estimés" in estimee and "relevés" not in estimee
    assert "relevés" in mesuree
