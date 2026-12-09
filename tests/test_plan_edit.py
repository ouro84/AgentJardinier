"""Editing the plans from the app (ADR 0017): created rooms and zones, rename,
hide, delete, and the write path. Works on copies of the shipped config in
tmp_path; zero network."""

import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agentjardinier import rooms
from agentjardinier.app import create_app
from agentjardinier.inventory import load_inventory
from agentjardinier.plan_edit import fit_repere
from agentjardinier.plans import load_plans
from agentjardinier.rooms import load_rooms, room_label
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": "Bearer api-token-value"}

INVENTORY_YAML = """\
plants:
  - id: pothos
    nom: Pothos
    espece: Epipremnum aureum
    piece: climate.salon
    exigences: {froid: 13, chaud: 30, air_sec: 40, air_humide: 60}
  - id: citronnier
    nom: Citronnier
    espece: Citrus limon
    piece: jardin
    zone: terrasse
    mode: pot
    exigences: {froid: 5, chaud: 35, air_sec: 30, air_humide: 80}
"""

VERANDA = [[2000, 850], [2300, 850], [2300, 1150], [2000, 1150]]  # indoor plan, free corner
POTAGER = [[300, 300], [500, 300], [500, 450], [300, 450]]  # garden plan, on the lawn


@pytest.fixture
def client(clean_env, tmp_path):
    for key, value in {
        "HA_BASE_URL": "http://192.0.2.10:8123",
        "HA_TOKEN": "ha-token-value",
        "API_BEARER_TOKEN": "api-token-value",
        "OPENROUTER_API_KEY": "test-openrouter-key",
        "ZAI_API_KEY": "test-zai-key",
        "GOOGLE_API_KEY": "test-google-key",
    }.items():
        clean_env.setenv(key, value)
    rooms_path = tmp_path / "rooms.yaml"
    plans_path = tmp_path / "plans.yaml"
    shutil.copy(REPO_ROOT / "config" / "rooms.yaml", rooms_path)
    shutil.copy(REPO_ROOT / "config" / "plans.yaml", plans_path)
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(INVENTORY_YAML, encoding="utf-8")
    rooms.configure(load_rooms(rooms_path, plans_path))
    store = SqliteSnapshotStore(tmp_path / "a.db")
    store.migrate()
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(inventory_path),
        None,
        inventory_path=inventory_path,
        plans=load_plans(plans_path),
        plans_path=plans_path,
        rooms_path=rooms_path,
    )
    test_client = TestClient(app)
    test_client.plans_path = plans_path  # type: ignore[attr-defined]
    yield test_client
    rooms.configure(rooms.EMPTY)


def _plans(client):
    return {p["id"]: p for p in client.get("/plans", headers=HEADERS).json()["plans"]}


def _shape(client, plan, shape_id):
    return next(s for s in _plans(client)[plan]["formes"] if s["id"] == shape_id)


def _post(client, plan, body):
    return client.post(f"/plans/{plan}/formes", json=body, headers=HEADERS)


# -- the repère fit -------------------------------------------------------------


def test_the_fit_brings_plan_units_close_to_rooms_yaml(client):
    plans = client.app.state.plans
    scale, tx, ty = fit_repere(plans, plans.plans[0])  # type: ignore[misc]
    assert 0.4 < scale < 0.52
    salon = next(r for r in rooms.get_registry().rooms if r.id == "climate.salon")
    # the salon's shape centre maps within about one room of its sensor (the sensors are not at the centres)
    assert abs(scale * 1525 + tx - salon.x) < 150


# -- creating -----------------------------------------------------------------------


def test_drawing_a_piece_creates_an_estimated_room_without_a_restart(client):
    response = _post(client, "interieur", {"type": "piece", "label": "Véranda", "points": VERANDA})
    assert response.status_code == 201
    assert response.json() == {"id": "veranda", "ref": "veranda"}
    assert room_label("veranda") == "Véranda"
    assert rooms.is_estimated("veranda")
    written = yaml.safe_load(client.plans_path.read_text(encoding="utf-8"))
    created = written["pieces"][0]
    assert created["id"] == "veranda" and created["x"] > 500  # the right of the house
    assert _shape(client, "interieur", "veranda")["label"] == "Véranda"
    # it also loads back from the file, as at the next start
    assert "veranda" in {r.id for r in load_rooms(client.plans_path.parent / "rooms.yaml", client.plans_path).rooms}


def test_drawing_a_zone_adds_it_to_the_garden(client):
    response = _post(
        client,
        "exterieur",
        {"type": "zone", "label": "Potager", "points": POTAGER, "abri": "abrite", "exposition": "plein sud"},
    )
    assert response.status_code == 201
    found = rooms.zone_by_id("potager")
    assert found is not None and found[0].id == "jardin"
    assert (found[1].abri, found[1].exposition) == ("abrite", "plein sud")


def test_drawing_a_decor_creates_no_room(client):
    before = rooms.get_registry()
    assert _post(client, "exterieur", {"type": "decor", "label": "Abri", "points": POTAGER}).status_code == 201
    assert rooms.get_registry() == before


def test_a_label_already_used_gets_a_distinct_id(client):
    _post(client, "interieur", {"type": "piece", "label": "Cuisine", "points": VERANDA})
    assert rooms.is_estimated("cuisine_2")


@pytest.mark.parametrize(
    ("plan", "body"),
    [
        ("interieur", {"type": "zone", "label": "X", "points": VERANDA}),  # zone on the house
        ("exterieur", {"type": "piece", "label": "X", "points": POTAGER}),  # piece in the garden
        ("interieur", {"type": "piece", "label": "X", "points": [[0, 0], [9999, 0], [0, 50]]}),  # outside
        ("interieur", {"type": "piece", "label": "X", "points": [[0, 0], [5, 5]]}),  # < 3 points
        ("interieur", {"type": "piece", "label": "", "points": VERANDA}),
        ("exterieur", {"type": "zone", "label": "X", "points": POTAGER, "piece": "salon"}),
        ("etage", {"type": "decor", "label": "X", "points": VERANDA}),
    ],
)
def test_a_refused_drawing_changes_nothing(client, plan, body):
    file_before = client.plans_path.read_text(encoding="utf-8")
    registry_before = rooms.get_registry()
    assert _post(client, plan, body).status_code in (404, 422)
    assert client.plans_path.read_text(encoding="utf-8") == file_before
    assert rooms.get_registry() == registry_before
    assert not client.plans_path.with_name("plans.yaml.tmp").exists()


# -- updating -------------------------------------------------------------------------


def _put(client, plan, shape_id, body):
    return client.put(f"/plans/{plan}/formes/{shape_id}", json=body, headers=HEADERS)


def test_moving_a_shape_rewrites_its_points(client):
    points = [[100, 100], [500, 100], [500, 600], [100, 600]]
    assert _put(client, "interieur", "nathan", {"points": points}).status_code == 200
    assert _shape(client, "interieur", "nathan")["points"] == [[float(x), float(y)] for x, y in points]


def test_hiding_a_shape_is_visual_only(client):
    assert _put(client, "exterieur", "massif", {"masque": True}).status_code == 200
    assert _shape(client, "exterieur", "massif")["masque"] is True
    assert rooms.zone_by_id("massif") is not None  # the zone and its plants stay


def test_renaming_a_hand_written_room_renames_it_on_the_plan_only(client):
    assert _put(client, "interieur", "wc", {"label": "Toilettes"}).status_code == 200
    assert _shape(client, "interieur", "wc")["label"] == "Toilettes"
    assert room_label("wc") == "WC"


def test_renaming_a_room_made_here_renames_the_room(client):
    _post(client, "interieur", {"type": "piece", "label": "Véranda", "points": VERANDA})
    assert _put(client, "interieur", "veranda", {"label": "Jardin d'hiver"}).status_code == 200
    assert room_label("veranda") == "Jardin d'hiver"
    assert _shape(client, "interieur", "veranda")["label"] == "Jardin d'hiver"


def test_a_zone_made_here_can_change_its_shelter_but_a_hand_written_one_cannot(client):
    _post(client, "exterieur", {"type": "zone", "label": "Potager", "points": POTAGER})
    assert _put(client, "exterieur", "potager", {"abri": "sous_abri"}).status_code == 200
    assert rooms.zone_by_id("potager")[1].abri == "sous_abri"  # type: ignore[index]
    assert _put(client, "exterieur", "massif", {"abri": "sous_abri"}).status_code == 422
    assert rooms.zone_by_id("massif")[1].abri == "decouvert"  # type: ignore[index]


def test_a_refused_update_keeps_the_state(client):
    before = _plans(client)
    assert _put(client, "interieur", "nathan", {"points": [[0, 0], [9999, 0], [0, 5]]}).status_code == 422
    assert _plans(client) == before
    assert _put(client, "interieur", "ghost", {"masque": True}).status_code == 404


# -- deleting -------------------------------------------------------------------------


def _delete(client, plan, shape_id):
    return client.delete(f"/plans/{plan}/formes/{shape_id}", headers=HEADERS)


def test_deleting_a_shape_removes_the_room_made_with_it(client):
    _post(client, "interieur", {"type": "piece", "label": "Véranda", "points": VERANDA})
    assert _delete(client, "interieur", "veranda").status_code == 204
    assert "veranda" not in rooms.known_room_ids()
    assert "pieces" not in yaml.safe_load(client.plans_path.read_text(encoding="utf-8"))


def test_a_shape_with_plants_cannot_be_deleted(client):
    assert _delete(client, "interieur", "salon").status_code == 422  # the pothos
    assert _delete(client, "exterieur", "terrasse").status_code == 422  # the citronnier
    assert _shape(client, "interieur", "salon")


def test_deleting_the_shape_of_a_hand_written_room_keeps_the_room(client):
    assert _delete(client, "interieur", "wc").status_code == 204
    assert "wc" in rooms.known_room_ids()
    assert _delete(client, "interieur", "wc").status_code == 404


def test_the_plan_endpoints_need_the_bearer(client):
    assert client.post("/plans/interieur/formes", json={}).status_code == 401
    assert client.put("/plans/interieur/formes/wc", json={}).status_code == 401
    assert client.delete("/plans/interieur/formes/wc").status_code == 401


def test_without_a_writable_plans_file_the_edit_surface_is_503(clean_env, tmp_path):
    for key, value in {
        "HA_BASE_URL": "http://192.0.2.10:8123",
        "HA_TOKEN": "t",
        "API_BEARER_TOKEN": "api-token-value",
        "OPENROUTER_API_KEY": "k",
        "ZAI_API_KEY": "k",
        "GOOGLE_API_KEY": "k",
    }.items():
        clean_env.setenv(key, value)
    client = TestClient(create_app(load_settings(env_file=None), RuntimeStatus()))
    assert _post(client, "interieur", {"type": "decor", "label": "X", "points": VERANDA}).status_code in (404, 503)
