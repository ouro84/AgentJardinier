"""Rentrée and sortie (ADR 0014): the pure move, then the Declaration paths
(POST /declarations and the MCP tool share ``register_declaration``)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agentjardinier import rooms
from agentjardinier.app import create_app, register_declaration
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.inventory import Plant, PlantRequirements, load_inventory
from agentjardinier.movement import MovementError, apply_movement
from agentjardinier.rooms import Room, RoomRegistry, Zone
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": "Bearer api-token-value"}


@pytest.fixture(autouse=True)
def _garden():
    rooms.configure(
        RoomRegistry(
            rooms=(
                Room("cuisine", "Cuisine", 10.0, 10.0),
                Room(
                    "jardin",
                    "Jardin",
                    exterieur=True,
                    zones=(Zone("terrasse", "Terrasse"), Zone("massif", "Massif nord")),
                ),
                Room("potager", "Potager", exterieur=True, zones=(Zone("buttes", "Buttes"),)),
            )
        )
    )
    yield
    rooms.configure(rooms.EMPTY)


def _pot(**overrides) -> Plant:
    base = dict(
        id="olivier", nom="Olivier", espece="Olea europaea", piece="jardin",
        zone="terrasse", mode="pot", hivernage="rentrer", piece_hiver="cuisine",
        fragile_vent=True, exigences=PlantRequirements(),
    )
    base.update(overrides)
    return Plant(**base)


def _indoor(**overrides) -> Plant:
    base = dict(id="pothos", nom="Pothos", espece="Epipremnum aureum", piece="cuisine",
                exigences=PlantRequirements())
    base.update(overrides)
    return Plant(**base)


# --- the pure move ----------------------------------------------------------------


def test_rentree_goes_to_the_winter_room_by_default_and_loses_its_zone():
    plants, moved, label = apply_movement([_pot(), _indoor()], "olivier", "rentree", None)
    assert (moved.piece, moved.zone, label) == ("cuisine", None, "Cuisine")
    assert (moved.mode, moved.hivernage, moved.piece_hiver, moved.fragile_vent) == (
        "pot", "rentrer", "cuisine", True,
    )
    assert plants[1] == _indoor()  # the others are untouched


def test_rentree_accepts_an_explicit_indoor_room_and_matches_nom_or_id_loosely():
    _plants, moved, _ = apply_movement([_pot()], "  OLIVIER ", "rentree", "cuisine")
    assert moved.piece == "cuisine"
    _plants, moved, _ = apply_movement([_pot(nom="Olivier du fond")], "olivier", "rentree", "cuisine")
    assert moved.nom == "Olivier du fond"


@pytest.mark.parametrize(
    ("plant", "destination", "message"),
    [
        (_indoor(), None, "déjà à l'intérieur"),
        (_pot(mode="pleine_terre"), "cuisine", "pleine terre"),
        (_pot(hivernage=None, piece_hiver=None), None, "Pièce d'arrivée requise"),
        (_pot(), "jardin", "intérieur"),
        (_pot(), "salle_inconnue", "intérieur"),
    ],
)
def test_a_refused_rentree(plant, destination, message):
    with pytest.raises(MovementError, match=message):
        apply_movement([plant], plant.nom, "rentree", destination)


def test_sortie_picks_a_zone_and_its_room():
    inside = _indoor(mode="pot")
    _plants, moved, label = apply_movement([inside], "pothos", "sortie", "buttes")
    assert (moved.piece, moved.zone, label) == ("potager", "buttes", "Buttes (Potager)")


@pytest.mark.parametrize(
    ("plant", "destination", "message"),
    [
        (_pot(), "massif", "déjà dehors"),
        (_indoor(), None, "Zone d'arrivée requise"),
        (_indoor(), "cuisine", "Zone inconnue"),
        (_indoor(), "jardin", "Zone inconnue"),  # a room is not a zone
    ],
)
def test_a_refused_sortie(plant, destination, message):
    with pytest.raises(MovementError, match=message):
        apply_movement([plant], plant.nom, "sortie", destination)


def test_unknown_plant_and_unknown_type():
    with pytest.raises(MovementError, match="Plante inconnue"):
        apply_movement([_pot()], "fantôme", "rentree", "cuisine")
    with pytest.raises(MovementError, match="inconnu"):
        apply_movement([_pot()], "olivier", "deplacement", "cuisine")


# --- the Declaration path -----------------------------------------------------------------

INVENTORY = {
    "plants": [
        {"id": "olivier", "nom": "Olivier", "espece": "Olea europaea", "piece": "jardin",
         "zone": "terrasse", "mode": "pot", "hivernage": "rentrer", "piece_hiver": "cuisine",
         "fragile_vent": True},
        {"id": "pleine_terre", "nom": "Rosier", "espece": "Rosa", "piece": "jardin",
         "zone": "massif", "mode": "pleine_terre"},
        {"id": "pothos", "nom": "Pothos", "espece": "Epipremnum aureum", "piece": "cuisine"},
    ]
}


@pytest.fixture
def harness(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "k")
    clean_env.setenv("ZAI_API_KEY", "k")
    clean_env.setenv("GOOGLE_API_KEY", "k")
    settings = load_settings(env_file=None)
    path = tmp_path / "inventory.yaml"
    path.write_text(yaml.safe_dump(INVENTORY), encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    app = create_app(
        settings, RuntimeStatus(), None, store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(path),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        inventory_path=path,
    )
    return app, store, path, TestClient(app)


def _plant_yaml(path: Path, plant_id: str) -> dict:
    return next(p for p in yaml.safe_load(path.read_text(encoding="utf-8"))["plants"] if p["id"] == plant_id)


def test_rentree_declaration_moves_the_plant_and_records_where(harness):
    app, store, path, client = harness
    response = client.post(
        "/declarations", headers=HEADERS, json={"plante": "Olivier", "type": "rentree"}
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["type"], body["piece"], body["zone"], body["arrivee"]) == (
        "rentree", "cuisine", None, "Cuisine",
    )
    assert body["note"] == "arrivée : Cuisine"
    written = _plant_yaml(path, "olivier")
    assert written["piece"] == "cuisine" and "zone" not in written
    assert written["hivernage"] == "rentrer" and written["fragile_vent"] is True
    assert app.state.inventory.get("olivier").piece == "cuisine"  # live, no restart
    last = store.last_declaration_per_type("Olivier")["rentree"]
    assert last[1] == "arrivée : Cuisine"


def test_sortie_declaration_brings_the_plant_back_to_a_zone(harness):
    app, _store, path, client = harness
    client.post("/declarations", headers=HEADERS, json={"plante": "Olivier", "type": "rentree"})
    response = client.post(
        "/declarations", headers=HEADERS,
        json={"plante": "olivier", "type": "sortie", "piece": "massif", "note": "premiers beaux jours"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["note"] == "premiers beaux jours (arrivée : Massif nord (Jardin))"
    written = _plant_yaml(path, "olivier")
    assert (written["piece"], written["zone"]) == ("jardin", "massif")
    assert app.state.inventory.get("olivier").zone == "massif"


@pytest.mark.parametrize(
    "payload",
    [
        {"plante": "Rosier", "type": "rentree", "piece": "cuisine"},  # pleine terre
        {"plante": "Pothos", "type": "rentree"},  # already inside
        {"plante": "Pothos", "type": "sortie"},  # zone required
        {"plante": "Pothos", "type": "sortie", "piece": "inconnue"},
        {"plante": "Fantôme", "type": "rentree", "piece": "cuisine"},
        {"plante": "Olivier", "type": "rentree", "piece": "jardin"},  # not an indoor room
    ],
)
def test_a_refused_move_is_a_422_and_writes_nothing(harness, payload):
    app, store, path, client = harness
    before = path.read_text(encoding="utf-8")
    response = client.post("/declarations", headers=HEADERS, json=payload)
    assert response.status_code == 422, response.text
    assert path.read_text(encoding="utf-8") == before
    assert store.last_declaration_per_type(payload["plante"]) == {}


def test_other_declaration_types_ignore_piece_and_never_touch_the_inventory(harness):
    app, _store, path, client = harness
    before = path.read_text(encoding="utf-8")
    response = client.post(
        "/declarations", headers=HEADERS,
        json={"plante": "Olivier", "type": "arrosage", "piece": "cuisine"},
    )
    assert response.status_code == 201
    assert "arrivee" not in response.json()
    assert path.read_text(encoding="utf-8") == before


def test_register_declaration_needs_a_writable_inventory_for_a_move(tmp_path):
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    with pytest.raises(MovementError, match="Inventaire non modifiable"):
        register_declaration(store, None, "Olivier", "rentree", piece="cuisine")
    assert store.last_declaration_per_type("Olivier") == {}


MCP_HEADERS = {
    **HEADERS,
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "Host": "localhost",
}


def _mcp_call(client, arguments):
    import json  # noqa: PLC0415

    payload = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "declare_care", "arguments": arguments},
    }
    body = client.post("/mcp", json=payload, headers=MCP_HEADERS).json()
    result = body["result"]
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def test_the_mcp_tool_moves_a_plant_like_the_endpoint(harness):
    app, _store, path, _client = harness
    with TestClient(app) as client:  # lifespan: the MCP session manager runs (once)
        out = _mcp_call(client, {"plante": "olivier", "type": "rentree", "piece": "cuisine"})
        assert out["type"] == "rentree" and out["piece"] == "cuisine"
        assert _plant_yaml(path, "olivier")["piece"] == "cuisine"
        assert app.state.inventory.get("olivier").piece == "cuisine"
        back = _mcp_call(client, {"plante": "olivier", "type": "sortie", "piece": "terrasse"})
        assert (back["piece"], back["zone"]) == ("jardin", "terrasse")
        before = path.read_text(encoding="utf-8")
        refused = _mcp_call(client, {"plante": "Rosier", "type": "rentree", "piece": "cuisine"})
        assert "pleine terre" in refused["erreur"]
        assert path.read_text(encoding="utf-8") == before
