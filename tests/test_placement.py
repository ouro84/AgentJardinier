"""Placing plants on the plans (ADR 0017): position field, pure placement and
the two endpoints. Zero network, shipped config, real inventory.yaml on tmp_path.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agentjardinier import rooms
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import inventory_from_yaml, load_inventory
from agentjardinier.inventory_writer import serialize
from agentjardinier.movement import apply_movement
from agentjardinier.placement import PlacementError, locate, place, unplace
from agentjardinier.plans import load_plans
from agentjardinier.rooms import load_rooms
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
ROOMS_PATH = REPO_ROOT / "config" / "rooms.yaml"
PLANS_PATH = REPO_ROOT / "config" / "plans.yaml"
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

# Percent of the plan: the middle of the salon, of Nathan's room, of the
# terrasse and of the massif (centres of their shapes), and a wall.
SALON = (60, 50)
NATHAN = (13, 30)
TERRASSE = (50.5, 51.5)
MASSIF = (62, 29)
HORS_PIECE = (1, 1)


@pytest.fixture(autouse=True)
def _registry():
    rooms.configure(load_rooms(ROOMS_PATH, PLANS_PATH))
    yield
    rooms.configure(rooms.EMPTY)


@pytest.fixture
def plans():
    return load_plans(PLANS_PATH)


def _plants(text=INVENTORY_YAML):
    return list(inventory_from_yaml(text).raw_plants)


# -- the position field ---------------------------------------------------


def test_position_round_trips_through_the_yaml():
    plants = _plants(INVENTORY_YAML.replace("piece: climate.salon", "piece: climate.salon\n    position: {x: 12.5, y: 40}"))
    assert plants[0].position == (12.5, 40.0)
    assert "position:" in serialize(plants)
    assert inventory_from_yaml(serialize(plants)).raw_plants[0].position == (12.5, 40.0)


def test_a_plant_without_position_writes_none():
    assert "position" not in serialize(_plants())


@pytest.mark.parametrize(
    "bad",
    ["{x: 120, y: 5}", "{x: 5}", "{x: a, y: 5}", "12", "{x: 5, y: 5, z: 1}", "{x: true, y: 5}"],
)
def test_an_invalid_position_is_rejected(bad):
    text = INVENTORY_YAML.replace("piece: climate.salon", f"piece: climate.salon\n    position: {bad}")
    with pytest.raises(ValueError):
        inventory_from_yaml(text)


def test_going_out_or_coming_in_clears_the_position():
    plants = _plants(INVENTORY_YAML.replace("zone: terrasse", "zone: terrasse\n    position: {x: 50, y: 50}"))
    moved, plant, _ = apply_movement(plants, "citronnier", "rentree", "climate.salon")
    assert plant.position is None


# -- locating a point -------------------------------------------------------


def _plan(plans, plan_id):
    return next(p for p in plans.plans if p.id == plan_id)


def test_a_point_finds_the_room_or_zone_under_it(plans):
    assert locate(_plan(plans, "interieur"), *SALON).ref == "climate.salon"
    assert locate(_plan(plans, "interieur"), *NATHAN).ref == "climate.bureau"
    assert locate(_plan(plans, "exterieur"), *TERRASSE).ref == "terrasse"
    assert locate(_plan(plans, "exterieur"), *MASSIF).ref == "massif"


def test_a_point_outside_every_room_finds_nothing(plans):
    assert locate(_plan(plans, "interieur"), *HORS_PIECE) is None
    # the garden's decor (parcelle, maison, pool) is never a place
    assert locate(_plan(plans, "exterieur"), 20, 80) is None


def test_the_last_shape_wins_where_shapes_overlap(plans):
    # salle d'eau is drawn after (on top of) the parents' room it sits in
    assert locate(_plan(plans, "interieur"), 15.4, 55.7).ref == "salle_d_eau"


def test_a_hidden_shape_is_not_a_place(plans):
    interieur = _plan(plans, "interieur")
    from dataclasses import replace

    masque = replace(
        interieur,
        shapes=tuple(replace(s, masque=True) if s.id == "salon" else s for s in interieur.shapes),
    )
    assert locate(masque, *SALON) is None


# -- placing ------------------------------------------------------------------


def test_placing_sets_the_position_and_keeps_the_room(plans):
    plants, plant, label = place(_plants(), "pothos", plans, "interieur", *SALON)
    assert plant.position == SALON and plant.piece == "climate.salon" and label == "Salon"
    assert next(p for p in plants if p.id == "citronnier").position is None


def test_dropping_a_plant_in_another_room_changes_its_room(plans):
    _, plant, label = place(_plants(), "pothos", plans, "interieur", *NATHAN)
    assert plant.piece == "climate.bureau" and plant.zone is None and label == "Bureau"


def test_dropping_a_plant_in_another_zone_changes_its_zone(plans):
    _, plant, label = place(_plants(), "citronnier", plans, "exterieur", *MASSIF)
    assert (plant.piece, plant.zone) == ("jardin", "massif") and label == "Massif"


def test_going_out_or_in_is_not_a_placement(plans):
    with pytest.raises(PlacementError, match="sortie"):
        place(_plants(), "pothos", plans, "exterieur", *MASSIF)
    with pytest.raises(PlacementError, match="rentrée"):
        place(_plants(), "citronnier", plans, "interieur", *SALON)


@pytest.mark.parametrize(
    "args",
    [("ghost", "interieur", *SALON), ("pothos", "etage", *SALON), ("pothos", "interieur", *HORS_PIECE)],
)
def test_an_unplaceable_request_is_refused(plans, args):
    with pytest.raises(PlacementError):
        place(_plants(), args[0], plans, *args[1:])


def test_unplacing_clears_the_position(plans):
    plants, _, _ = place(_plants(), "pothos", plans, "interieur", *SALON)
    cleared, plant = unplace(plants, "pothos")
    assert plant.position is None
    with pytest.raises(PlacementError):
        unplace(cleared, "ghost")


# -- endpoints ----------------------------------------------------------------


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
    path = tmp_path / "inventory.yaml"
    path.write_text(INVENTORY_YAML, encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    fixtures = Path(__file__).parent / "fixtures"
    states = [
        *json.loads((fixtures / "airzone_climate.json").read_text(encoding="utf-8")),
        json.loads((fixtures / "weather_forecast_maison.json").read_text(encoding="utf-8")),
    ]
    store.save_cycle(datetime(2026, 1, 15, 10, 0, tzinfo=UTC), [HaState.model_validate(o) for o in states])
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(path),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        inventory_path=path,
        plans=load_plans(PLANS_PATH),
    )
    test_client = TestClient(app)
    test_client.inventory_path = path  # type: ignore[attr-defined]
    return test_client


def _put(client, plant_id, plan, point):
    return client.put(
        f"/inventory/plants/{plant_id}/position",
        json={"plan": plan, "x": point[0], "y": point[1]},
        headers=HEADERS,
    )


def test_put_position_writes_the_yaml_and_reloads(client):
    response = _put(client, "pothos", "interieur", NATHAN)
    assert response.status_code == 200
    assert response.json() == {"id": "pothos", "piece": "climate.bureau", "zone": None, "lieu": "Bureau"}
    written = yaml.safe_load(client.inventory_path.read_text(encoding="utf-8"))["plants"][0]
    assert written["piece"] == "climate.bureau" and written["position"] == {"x": 13.0, "y": 30.0}
    assert client.app.state.inventory.get("pothos").position == (13.0, 30.0)


def test_put_position_requires_the_bearer(client):
    body = {"plan": "interieur", "x": 1, "y": 1}
    assert client.put("/inventory/plants/pothos/position", json=body).status_code == 401


@pytest.mark.parametrize(
    ("plant_id", "plan", "point", "status"),
    [
        ("ghost", "interieur", SALON, 404),
        ("pothos", "interieur", HORS_PIECE, 422),
        ("pothos", "exterieur", MASSIF, 422),  # going out is a Declaration
        ("pothos", "interieur", (101, 5), 422),  # outside 0-100
        ("pothos", "etage", SALON, 422),
    ],
)
def test_put_position_refusals(client, plant_id, plan, point, status):
    before = client.inventory_path.read_text(encoding="utf-8")
    assert _put(client, plant_id, plan, point).status_code == status
    assert client.inventory_path.read_text(encoding="utf-8") == before


def test_delete_position_sends_the_plant_back_to_the_tray(client):
    _put(client, "pothos", "interieur", SALON)
    assert client.delete("/inventory/plants/pothos/position", headers=HEADERS).status_code == 204
    assert client.app.state.inventory.get("pothos").position is None
    assert client.delete("/inventory/plants/ghost/position", headers=HEADERS).status_code == 404


def test_the_inventory_payload_carries_the_position(client):
    _put(client, "pothos", "interieur", SALON)
    plants = {p["id"]: p for p in client.get("/inventory", headers=HEADERS).json()["plants"]}
    assert plants["pothos"]["position"] == {"x": 60.0, "y": 50.0}
    assert plants["citronnier"]["position"] is None


def _form(piece, **extra):
    return {
        "nom": "Pothos",
        "espece": "Epipremnum aureum",
        "piece": piece,
        "exigences": {"froid": 13, "chaud": 30, "air_sec": 40, "air_humide": 60},
        **extra,
    }


def test_editing_a_plant_keeps_its_position_while_it_stays_in_place(client):
    _put(client, "pothos", "interieur", SALON)
    response = client.put("/inventory/plants/pothos", json=_form("climate.salon", pot="12 cm"), headers=HEADERS)
    assert response.status_code == 200
    assert client.app.state.inventory.get("pothos").position == (60.0, 50.0)


def test_editing_the_room_of_a_plant_drops_its_position(client):
    _put(client, "pothos", "interieur", SALON)
    response = client.put("/inventory/plants/pothos", json=_form("climate.bureau"), headers=HEADERS)
    assert response.status_code == 200
    assert client.app.state.inventory.get("pothos").position is None
