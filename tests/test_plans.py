"""Plans of the house and the garden (ADR 0017): loader, registry merge, /plans.

Zero network. Shapes are validated against the shipped ``config/rooms.yaml``.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier import rooms
from agentjardinier.app import create_app
from agentjardinier.plans import load_plans, plans_payload
from agentjardinier.rooms import load_rooms
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings

REPO_ROOT = Path(__file__).resolve().parents[1]
ROOMS_PATH = REPO_ROOT / "config" / "rooms.yaml"
PLANS_PATH = REPO_ROOT / "config" / "plans.yaml"
HEADERS = {"Authorization": "Bearer api-token-value"}


@pytest.fixture(autouse=True)
def _registry():
    rooms.configure(load_rooms(ROOMS_PATH, PLANS_PATH))
    yield
    rooms.configure(rooms.EMPTY)


def _plans_file(tmp_path, body: str) -> Path:
    path = tmp_path / "plans.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def _indoor(shape: str) -> str:
    return (
        "plans:\n  interieur:\n    label: Maison\n    largeur: 100\n    hauteur: 100\n"
        f"    formes:\n      - {shape}\n"
    )


SQUARE = "points: [[0, 0], [10, 0], [10, 10]]"


def test_shipped_plans_file_is_valid():
    registry = load_plans(PLANS_PATH)
    assert [p.id for p in registry.plans] == ["interieur", "exterieur"]


def test_every_room_of_the_house_has_a_shape_on_the_indoor_plan():
    indoor = next(p for p in load_plans(PLANS_PATH).plans if p.id == "interieur")
    shaped = {s.ref for s in indoor.shapes if s.type == "piece"}
    expected = {r.id for r in rooms.get_registry().rooms if not r.exterieur}
    assert shaped == expected


def test_both_outdoor_zones_have_a_shape_on_the_garden_plan():
    outdoor = next(p for p in load_plans(PLANS_PATH).plans if p.id == "exterieur")
    assert {s.ref for s in outdoor.shapes if s.type == "zone"} == {"massif", "terrasse"}


def test_north_points_up_left_on_the_house_and_up_on_the_garden():
    by_id = {p.id: p for p in load_plans(PLANS_PATH).plans}
    assert by_id["interieur"].nord == 315
    assert by_id["exterieur"].nord == 0


def test_the_garden_house_is_the_lidar_outline_of_the_indoor_plan():
    outdoor = next(p for p in load_plans(PLANS_PATH).plans if p.id == "exterieur")
    maison = next(s for s in outdoor.shapes if s.id == "maison")
    assert len(maison.points) == 8  # the indoor footprint: main block, cellier jut and notch
    assert maison.style == "bati"


def test_decor_styles_are_closed_and_only_for_decor(tmp_path):
    ok = _indoor(f"{{id: a, type: decor, style: eau, {SQUARE}}}")
    assert load_plans(_plans_file(tmp_path, ok)).plans[0].shapes[0].style == "eau"
    for bad in (
        f"{{id: a, type: decor, style: lave, {SQUARE}}}",
        f"{{id: a, type: piece, ref: wc, style: eau, {SQUARE}}}",
    ):
        with pytest.raises(SystemExit):
            load_plans(_plans_file(tmp_path, _indoor(bad)))


def test_missing_file_gives_no_plan(tmp_path):
    assert load_plans(tmp_path / "absent.yaml").plans == ()


@pytest.mark.parametrize(
    "shape",
    [
        f"{{id: a, type: piece, ref: grenier, {SQUARE}}}",  # unknown room
        f"{{id: a, type: piece, ref: jardin, {SQUARE}}}",  # outdoor room, not a piece
        f"{{id: a, type: zone, ref: massif, {SQUARE}}}",  # zone on the indoor plan
        f"{{id: a, type: decor, ref: wc, {SQUARE}}}",  # decor with a ref
        f"{{id: a, type: piece, ref: wc, label: '', {SQUARE}}}",  # empty label
        "{id: a, type: piece, ref: wc, points: [[0, 0], [10, 0]]}",  # < 3 points
        "{id: a, type: piece, ref: wc, points: [[0, 0], [10, 0], [500, 5]]}",  # outside
        f"{{id: A, type: piece, ref: wc, {SQUARE}}}",  # id not a slug
        f"{{id: a, type: mur, {SQUARE}}}",  # unknown type
        f"{{id: a, type: piece, ref: wc, masque: oui, {SQUARE}}}",  # masque not a bool
    ],
)
def test_invalid_shapes_are_rejected(tmp_path, shape):
    with pytest.raises(SystemExit):
        load_plans(_plans_file(tmp_path, _indoor(shape)))


def test_a_room_with_two_shapes_is_rejected(tmp_path):
    body = _indoor(f"{{id: a, type: piece, ref: wc, {SQUARE}}}") + (
        f"      - {{id: b, type: piece, ref: wc, {SQUARE}}}\n"
    )
    with pytest.raises(SystemExit):
        load_plans(_plans_file(tmp_path, body))


def test_a_duplicate_shape_id_is_rejected(tmp_path):
    body = _indoor(f"{{id: a, type: piece, ref: wc, {SQUARE}}}") + (
        f"      - {{id: a, type: decor, {SQUARE}}}\n"
    )
    with pytest.raises(SystemExit):
        load_plans(_plans_file(tmp_path, body))


def test_an_unknown_plan_or_top_level_key_is_rejected(tmp_path):
    bad_plan = "plans:\n  etage:\n    label: X\n    largeur: 1\n    hauteur: 1\n"
    with pytest.raises(SystemExit):
        load_plans(_plans_file(tmp_path, bad_plan))
    with pytest.raises(SystemExit):
        load_plans(_plans_file(tmp_path, "autre: 1\n"))


def test_rooms_and_zones_created_in_plans_yaml_join_the_registry(tmp_path):
    path = _plans_file(
        tmp_path,
        "pieces:\n  - {id: veranda, label: Véranda, x: 10, y: 20}\n"
        "zones:\n  - {piece: jardin, id: potager, label: Potager, abri: decouvert}\n",
    )
    registry = load_rooms(ROOMS_PATH, path)
    assert "veranda" in {r.id for r in registry.rooms}
    garden = next(r for r in registry.rooms if r.id == "jardin")
    assert [z.id for z in garden.zones] == ["massif", "terrasse", "potager"]


@pytest.mark.parametrize(
    "body",
    [
        "pieces:\n  - {id: cuisine, label: Autre, x: 1, y: 1}\n",  # id already in rooms.yaml
        "zones:\n  - {piece: jardin, id: massif, label: Bis}\n",  # zone id already used
        "zones:\n  - {piece: cuisine, id: coin, label: Coin}\n",  # not an outdoor room
    ],
)
def test_a_clash_between_rooms_yaml_and_plans_yaml_fails_at_startup(tmp_path, body):
    with pytest.raises(SystemExit):
        load_rooms(ROOMS_PATH, _plans_file(tmp_path, body))


def test_payload_resolves_labels_from_the_registry():
    payload = plans_payload(load_plans(PLANS_PATH))
    indoor = payload["plans"][0]
    by_id = {s["id"]: s for s in indoor["formes"]}
    assert by_id["nathan"]["label"] == "Bureau"
    assert by_id["placards"]["label"] == "Placards"
    assert by_id["placards"]["ref"] is None
    outdoor = payload["plans"][1]
    assert {s["id"]: s["label"] for s in outdoor["formes"]}["massif"] == "Massif"


def test_plans_endpoint_requires_the_bearer_and_serves_the_shapes(clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    app = create_app(
        load_settings(env_file=None), RuntimeStatus(), plans=load_plans(PLANS_PATH)
    )
    client = TestClient(app)
    assert client.get("/plans").status_code == 401
    body = client.get("/plans", headers=HEADERS).json()
    assert [p["id"] for p in body["plans"]] == ["interieur", "exterieur"]


def test_plans_endpoint_is_empty_without_a_plans_file(clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    client = TestClient(create_app(load_settings(env_file=None), RuntimeStatus()))
    assert client.get("/plans", headers=HEADERS).json() == {"plans": []}
