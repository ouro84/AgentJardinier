"""GET /calendar: the dashboard's week calendar (read-only, bearer).

Zero network: a real SQLite store on tmp_path, thresholds and calendar
from the shipped config, a three-plant inventory on tmp_path. Declarations
are dated at midnight UTC so the service clock's time of day never moves
a day boundary.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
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
    exigences:
      air_sec: 40
    lumiere: moyen
    groupe: A
    arrosage: sec sur 2-3 cm
    saisonnalite: repos hivernal
  - id: plante_zz
    nom: Plante ZZ
    espece: Zamioculcas zamiifolia
    piece: climate.salon
    exigences:
      air_sec: 25
    lumiere: faible a fort indirect
    groupe: C
    arrosage: terreau sec complet
    saisonnalite: hiver quasi sec
  - id: kalanchoe
    nom: Kalanchoé
    espece: Kalanchoe blossfeldiana
    piece: climate.salon
    exigences:
      froid: 10
    lumiere: vif indirect
    groupe: C
    arrosage: sec complet
    saisonnalite: hiver sec
"""


def _settings(clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    return load_settings(env_file=None)


@pytest.fixture
def harness(clean_env, tmp_path):
    settings = _settings(clean_env)
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(INVENTORY_YAML, encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    app = create_app(
        settings,
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(inventory_path),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        inventory_path=inventory_path,
    )
    return store, TestClient(app)


def _declare(store, plante: str, type_: str, iso_day: str) -> None:
    store.create_declaration(
        plante=plante, type_=type_, date_declaree=f"{iso_day}T00:00:00+00:00"
    )


def _day(body: dict, iso_day: str) -> list[dict]:
    return next(d["echeances"] for d in body["jours"] if d["date"] == iso_day)


def test_requires_bearer(harness):
    _store, client = harness
    assert client.get("/calendar").status_code == 401
    assert (
        client.get("/calendar", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )


def test_is_503_until_the_surfaces_are_loaded(clean_env):
    app = create_app(_settings(clean_env), RuntimeStatus())
    response = TestClient(app).get("/calendar", headers=HEADERS)
    assert response.status_code == 503
    assert "Inventory surface unavailable" in response.json()["detail"]


@pytest.mark.parametrize("jours", [0, 32, -1])
def test_jours_out_of_bounds_is_422(harness, jours):
    _store, client = harness
    response = client.get("/calendar", params={"jours": jours}, headers=HEADERS)
    assert response.status_code == 422


def test_invalid_debut_is_422(harness):
    _store, client = harness
    response = client.get("/calendar", params={"debut": "28/11/2026"}, headers=HEADERS)
    assert response.status_code == 422


def test_shape_one_entry_per_day_even_empty(harness):
    _store, client = harness
    response = client.get(
        "/calendar", params={"debut": "2026-11-28"}, headers=HEADERS
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"generated_at", "debut", "jours", "saison", "fenetres", "notes"}
    datetime.fromisoformat(body["generated_at"])
    assert body["debut"] == "2026-11-28"
    assert [d["date"] for d in body["jours"]] == [
        "2026-11-28",
        "2026-11-29",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
    ]
    # No Déclaration at all: nothing is invented (Mode dégradé).
    assert all(d["echeances"] == [] for d in body["jours"])
    assert body["saison"] == "repos"


def test_defaults_to_today_over_seven_days(harness):
    _store, client = harness
    body = client.get("/calendar", headers=HEADERS).json()
    today = datetime.now(UTC).date()
    assert body["debut"] == today.isoformat()
    assert len(body["jours"]) == 7
    assert body["jours"][-1]["date"] == (today + timedelta(days=6)).isoformat()


def test_overdue_on_debut_sorted_late_first_then_by_name(harness):
    store, client = harness
    _declare(store, "Grand Pothos", "arrosage", "2026-11-11")  # A 14 j: 3 j late
    _declare(store, "Plante ZZ", "arrosage", "2026-10-20")  # C 30 j: 9 j late
    _declare(store, "Kalanchoé", "arrosage", "2026-10-29")  # C 30 j: due today
    body = client.get(
        "/calendar", params={"debut": "2026-11-28"}, headers=HEADERS
    ).json()
    assert _day(body, "2026-11-28") == [
        {
            "plante_id": "grand_pothos",
            "plante": "Grand Pothos",
            "type": "arrosage",
            "en_retard": True,
            "jours_retard": 3,
        },
        {
            "plante_id": "plante_zz",
            "plante": "Plante ZZ",
            "type": "arrosage",
            "en_retard": True,
            "jours_retard": 9,
        },
        {
            "plante_id": "kalanchoe",
            "plante": "Kalanchoé",
            "type": "arrosage",
            "en_retard": False,
            "jours_retard": 0,
        },
    ]
    assert all(d["echeances"] == [] for d in body["jours"][1:])


def test_recurring_projection_over_the_range(harness):
    store, client = harness
    _declare(store, "Grand Pothos", "arrosage", "2026-11-24")  # A repos: 14 j
    body = client.get(
        "/calendar", params={"debut": "2026-11-28", "jours": 31}, headers=HEADERS
    ).json()
    assert len(body["jours"]) == 31
    dues = [
        (d["date"], e["en_retard"])
        for d in body["jours"]
        for e in d["echeances"]
        if e["plante_id"] == "grand_pothos"
    ]
    assert dues == [("2026-12-08", False), ("2026-12-22", False)]


def test_plant_without_declaration_has_no_echeance(harness):
    store, client = harness
    _declare(store, "Grand Pothos", "arrosage", "2026-11-11")
    body = client.get(
        "/calendar", params={"debut": "2026-11-28", "jours": 31}, headers=HEADERS
    ).json()
    ids = {e["plante_id"] for d in body["jours"] for e in d["echeances"]}
    assert ids == {"grand_pothos"}


def test_engrais_outside_the_window_yields_nothing(harness):
    store, client = harness
    _declare(store, "Grand Pothos", "engrais", "2026-08-01")  # long overdue in summer
    body = client.get(
        "/calendar", params={"debut": "2026-11-28", "jours": 31}, headers=HEADERS
    ).json()
    assert all(d["echeances"] == [] for d in body["jours"])
    # Same Déclaration, open window: the overdue engrais shows up.
    body = client.get(
        "/calendar", params={"debut": "2027-04-10"}, headers=HEADERS
    ).json()
    first = _day(body, "2027-04-10")
    assert [(e["type"], e["en_retard"]) for e in first] == [("engrais", True)]


def test_overdue_matches_inventory_retards_for_today(harness):
    store, client = harness
    store.save_cycle(
        datetime(2026, 1, 15, 10, 0, tzinfo=UTC),
        [
            HaState.model_validate(obj)
            for obj in json.loads(
                (FIXTURES / "airzone_climate.json").read_text(encoding="utf-8")
            )
        ],
    )
    today = datetime.now(UTC).date()
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    late_by = 4
    declared = today - timedelta(days=calendar.arrosage_jours("A", today.month) + late_by)
    _declare(store, "Grand Pothos", "arrosage", declared.isoformat())

    inventory = client.get("/inventory", headers=HEADERS).json()
    pothos = next(p for p in inventory["plants"] if p["id"] == "grand_pothos")
    retard = next(r for r in pothos["retards"] if r["type"] == "arrosage")

    body = client.get("/calendar", headers=HEADERS).json()
    first = [e for e in body["jours"][0]["echeances"] if e["plante_id"] == "grand_pothos"]
    assert first == [
        {
            "plante_id": "grand_pothos",
            "plante": "Grand Pothos",
            "type": "arrosage",
            "en_retard": True,
            "jours_retard": retard["jours"] - pothos["arrosage_frequence_jours"],
        }
    ]
    assert first[0]["jours_retard"] == late_by
    # /inventory carries the same days-past-rhythm figure the UI renders.
    assert retard["jours_retard"] == late_by
    assert retard["frequence_jours"] == pothos["arrosage_frequence_jours"]


def test_fenetres_and_notes_follow_the_month_of_debut(harness):
    _store, client = harness
    november = client.get(
        "/calendar", params={"debut": "2026-11-28"}, headers=HEADERS
    ).json()
    # Pothos cuttings all year (exception); nothing else opens in November.
    assert november["fenetres"] == [
        {"action": "bouturage", "plantes": [{"id": "grand_pothos", "nom": "Grand Pothos"}]}
    ]
    assert len(november["notes"]) == 1
    note = november["notes"][0]
    assert note["plante_id"] == "kalanchoe"
    assert note["plante"] == "Kalanchoé"
    assert note["fragile"] is True
    assert "photopériode" in note["texte"]

    march = client.get(
        "/calendar", params={"debut": "2027-03-10"}, headers=HEADERS
    ).json()
    everyone = [
        {"id": "grand_pothos", "nom": "Grand Pothos"},
        {"id": "plante_zz", "nom": "Plante ZZ"},
        {"id": "kalanchoe", "nom": "Kalanchoé"},
    ]
    assert march["fenetres"] == [
        {"action": "rempotage", "plantes": everyone},
        {"action": "taille", "plantes": everyone},
        {"action": "bouturage", "plantes": [everyone[0]]},
    ]
    assert march["notes"] == []
    assert march["saison"] == "repos"
