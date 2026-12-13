"""Advice pipeline: GET /advice (issue #11).

Zero network: ``llm.generate`` is monkeypatched and its captured
system/prompt are asserted to contain exactly the arbitrated inputs -
the rules compute, the LLM only formulates (ADR 0002).
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from agentjardinier import advice, llm
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.llm import LlmResult
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

HEADERS = {"Authorization": "Bearer api-token-value"}
REPO_ROOT = Path(__file__).resolve().parent.parent


def _inventory() -> Inventory:
    return Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(
                    froid=13, chaud=30, air_sec=40, air_humide=60
                ),
                lumiere="moyen, faible toléré",
                groupe="A",
                arrosage="signal sec sur 2-3 cm",
                saisonnalite="repos d'hiver",
            ),
            Plant(
                id="kalanchoe",
                nom="Kalanchoé",
                espece="Kalanchoe blossfeldiana",
                piece="climate.salon",
                exigences=PlantRequirements(froid=10, air_sec=25),
                lumiere="vif indirect",
                groupe="C",
                arrosage="sec complet puis à fond",
                saisonnalite="hiver sec",
                note="toxique (NC)",
            ),
        ]
    )


def _states() -> list[HaState]:
    return [
        HaState(
            entity_id="climate.salon",
            state="idle",
            attributes={"current_temperature": 21.5, "current_humidity": 35},
        ),
        HaState(
            entity_id="weather.forecast_maison",
            state="cloudy",
            attributes={
                "temperature": 12.3,
                "humidity": 82,
                "cloud_coverage": 100,
            },
        ),
    ]


class _GenerateSpy:
    """Stands in for the LLM cascade; captures what the prompt contains."""

    def __init__(self, text: str = "Conseil de test : une action, datée.") -> None:
        self.text = text
        self.link = "openrouter:google/gemma-4-31b-it:free"
        self.calls: list[tuple[str, str]] = []

    def __call__(self, system, prompt, settings, *, transport=None):
        self.calls.append((system, prompt))
        return LlmResult(text=self.text, link=self.link)


@pytest.fixture
def harness(clean_env, tmp_path, monkeypatch):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    thresholds = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")
    spy = _GenerateSpy()
    monkeypatch.setattr(llm, "generate", spy)
    app = create_app(
        settings,
        RuntimeStatus(),
        None,
        store,
        thresholds,
        _inventory(),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
    )
    return store, spy, TestClient(app)


def _with_snapshots(store: SqliteSnapshotStore) -> None:
    now = datetime.now(UTC)
    store.save_cycle(now, _states())
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(now - timedelta(days=14)).isoformat(),
    )
    store.create_declaration(
        plante="Kalanchoé",
        type_="engrais",
        date_declaree=(now - timedelta(days=60)).isoformat(),
    )
    # An older duplicate type: the latest per type must win.
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(now - timedelta(days=30)).isoformat(),
    )


def test_requires_bearer(harness):
    _store, _spy, client = harness
    assert client.get("/advice").status_code == 401
    assert (
        client.get("/advice", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )


def test_is_503_before_first_snapshot(harness):
    _store, _spy, client = harness
    response = client.get("/advice", headers=HEADERS)
    assert response.status_code == 503
    assert "snapshot" in response.json()["detail"]


def test_unknown_plant_is_an_explicit_404(harness):
    store, _spy, client = harness
    _with_snapshots(store)
    response = client.get("/advice?plante=ficus_imaginaire", headers=HEADERS)
    assert response.status_code == 404
    assert "hors Inventaire" in response.json()["detail"]


def test_advice_resolves_the_canonical_nom(harness):
    store, spy, client = harness
    _with_snapshots(store)
    response = client.get(
        "/advice", params={"plante": "Grand Pothos"}, headers=HEADERS
    )
    assert response.status_code == 200
    assert response.json()["plante"] == "Grand Pothos"
    assert len(spy.calls) == 1


def test_advice_plant_key_matches_id_nom_case_and_accents(harness):
    store, spy, client = harness
    _with_snapshots(store)
    cases = {
        "grand_pothos": "Grand Pothos",  # id, exact
        "GRAND POTHOS": "Grand Pothos",  # nom, any case
        "kalanchoe": "Kalanchoé",  # id without the accent
        "kalanchoé": "Kalanchoé",  # nom, lowercase + accent
    }
    for key, expected_nom in cases.items():
        response = client.get(
            "/advice", params={"plante": key}, headers=HEADERS
        )
        assert response.status_code == 200, key
        assert response.json()["plante"] == expected_nom, key
    assert len(spy.calls) == len(cases)


def test_global_advice_contains_exactly_the_arbitrated_inputs(harness):
    store, spy, client = harness
    _with_snapshots(store)
    response = client.get("/advice", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["plante"] is None  # a whole-inventory Conseil has one plant? none.
    assert body["maillon"].startswith("openrouter:")
    assert body["conseil"].startswith("Conseil de test")

    system, prompt = spy.calls[0]
    # S2 upstream-strict: the system instruction is the locked one.
    assert system == advice.SYSTEM_INSTRUCTION
    assert "jamais de pesticide" in system
    assert "jamais de dosage chiffré" in system
    # Today's date + weather as raw context.
    assert prompt.startswith("Aujourd'hui : ")
    assert "Météo (Météo, weather.forecast_maison" in prompt
    assert "condition cloudy" in prompt
    # Per-plant states from RESOLVED thresholds: salon 35 % HR is dry for
    # the pothos (air_sec 40) but NOT for the kalanchoe (air_sec 25).
    assert "États actifs : air sec (air_sec)" in prompt
    assert "États actifs : aucun (la plante est dans sa zone)." in prompt
    assert "Seuils de la plante (air_sec/air_humide/froid/chaud) : 40/60/13/30" in prompt
    assert "25/70/10/30" in prompt  # partial overrides inherit the room
    # Declarations: latest per type, elapsed days computed by US.
    assert "arrosage : " in prompt
    assert "il y a 14 jour(s)" in prompt
    assert "il y a 30 jour(s)" not in prompt  # the older duplicate lost
    assert "aucune Déclaration connue pour" in prompt
    # Every inventory plant is present, no invented species.
    assert "Grand Pothos" in prompt and "Kalanchoé" in prompt

    # The Conseil is stored: material for M5, no deletion ever.
    assert store.recent_declarations(limit=1)  # sanity: store reads work
    with store._engine.connect() as connection:
        row = connection.execute(
            text("SELECT plante, maillon, texte FROM advice_log ORDER BY id DESC")
        ).first()
    assert row is not None
    assert row[0] is None  # whole-inventory Conseil: no single plant
    assert row[1].startswith("openrouter:")
    assert row[2].startswith("Conseil de test")
    # The S4 trace (ADR 0010): an asked Conseil, its exact prompt, its factors.
    with store._engine.connect() as connection:
        origine, stored_prompt, facteurs = connection.execute(
            text("SELECT origine, prompt, facteurs FROM advice_log ORDER BY id DESC")
        ).first()
    assert origine == "demande"
    assert stored_prompt == prompt
    facteurs = json.loads(facteurs)
    assert set(facteurs) == {"Grand Pothos", "Kalanchoé"}
    assert facteurs["Grand Pothos"]["climat"] == ["air_sec"]
    assert "climat" in facteurs["Grand Pothos"]["familles"]
    # The enriched inputs are in the prompt (a family only counts if sent).
    assert "Entretien (calculé par l'agent) :" in prompt
    assert "Saison (calendrier, ce mois) :" in prompt
    assert "Lumière de la pièce (Relevés caméra, 7 derniers jours) :" in prompt


def test_targeted_advice_covers_one_plant_only(harness):
    store, spy, client = harness
    _with_snapshots(store)
    response = client.get("/advice?plante=grand_pothos", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    # Asked by id, echoed on the canonical nom (the stored key).
    assert body["plante"] == "Grand Pothos"
    _system, prompt = spy.calls[0]
    assert "Grand Pothos" in prompt
    assert "Kalanchoé" not in prompt
    with store._engine.connect() as connection:
        row = connection.execute(
            text("SELECT plante FROM advice_log ORDER BY id DESC")
        ).first()
    # Stored under the canonical nom (what every reader filters on), not the
    # id that was asked for.
    assert row[0] == "Grand Pothos"


def test_cascade_exhaustion_is_a_503(harness, monkeypatch):
    store, _spy, client = harness
    _with_snapshots(store)

    def boom(system, prompt, settings, *, transport=None):
        raise llm.LlmError("All LLM links failed; no text was produced.")

    monkeypatch.setattr(llm, "generate", boom)
    response = client.get("/advice", headers=HEADERS)
    assert response.status_code == 503
    assert "no text was produced" in response.json()["detail"]
    # ADR 0011: an exhausted cascade is an Incident.
    rows = store.incidents_since("2000-01-01")
    assert [r["type"] for r in rows] == ["cascade_llm"]
    assert rows[0]["detail"].startswith("Conseil (demande) : All LLM links failed")
    # ...and an LLM call without a winner (cost journal).
    calls = store.llm_calls_since("2000-01-01")
    assert [(c["usage"], c["maillon"]) for c in calls] == [("conseil_demande", None)]


def test_a_served_advice_journals_its_llm_call(harness):
    store, spy, client = harness
    _with_snapshots(store)
    assert client.get("/advice", headers=HEADERS).status_code == 200
    calls = store.llm_calls_since("2000-01-01")
    assert [(c["usage"], c["maillon"]) for c in calls] == [("conseil_demande", spy.link)]


def test_last_declaration_per_type_picks_the_latest(harness):
    store, _spy, _client = harness
    _with_snapshots(store)
    latest = store.last_declaration_per_type("Grand Pothos")
    assert set(latest) == {"arrosage"}
    days = (
        datetime.now(UTC)
        - datetime.fromisoformat(latest["arrosage"][0].replace("Z", "+00:00"))
    ).days
    assert days == 14


# --- Enriched prompt and factors (ADR 0010 as amended, issue #22) ---


def _light(store, now, hours, lumiere, soleil):
    for h in hours:
        store.create_light_reading(now - timedelta(hours=h), lumiere, soleil, 40.0, 20.0)


def test_enriched_prompt_traces_every_family(harness):
    store, spy, _client = harness
    now = datetime(2026, 12, 13, 18, 0, tzinfo=UTC)  # December: repos season
    frost = [
        HaState(
            entity_id="climate.salon",
            state="idle",
            attributes={"current_temperature": 21.5, "current_humidity": 35},
        ),
        HaState(
            entity_id="weather.forecast_maison",
            state="snowy",
            attributes={"temperature": -3.0, "humidity": 90, "cloud_coverage": 100},
        ),
    ]
    store.save_cycle(now, frost)
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(now - timedelta(days=26)).isoformat(),
    )
    # Dark salon by day: 3 lit readings out of 14 sun-up ones; nights ignored.
    _light(store, now, range(1, 4), "naturelle", "above_horizon")
    _light(store, now, range(4, 15), "sombre", "above_horizon")
    _light(store, now, range(15, 40), "artificielle", "below_horizon")

    settings = load_settings(env_file=None)
    result = advice.generate_advice(
        settings,
        _inventory(),
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        now=now,
        origine="recap",
    )
    _system, prompt = spy.calls[-1]
    assert "Météo hors plage : gel (température sous 0 °C)." in prompt
    assert (
        "Entretien (calculé par l'agent) : arrosage en retard, 26 jour(s) depuis"
        " la dernière Déclaration pour une fréquence de 14 jour(s) (saison repos)."
    ) in prompt
    assert (
        "Lumière de la pièce (Relevés caméra, 7 derniers jours) : 14 Relevés soleil"
        " levé, 21 % en lumière naturelle (seuil 50 %) => pièce sombre de jour."
    ) in prompt
    # December: no seasonal window for the pothos (bouturage is all-year),
    # the kalanchoe photoperiod note is open and its sourced text is sent.
    assert "Saison (calendrier, ce mois) : aucune fenêtre ouverte." in prompt
    assert "Saison (calendrier, ce mois) : note de saison : floraison pilotée" in prompt

    with store._engine.connect() as connection:
        origine, raw = connection.execute(
            text("SELECT origine, facteurs FROM advice_log WHERE id = :i"),
            {"i": result["id"]},
        ).one()
    assert origine == "recap"
    facteurs = json.loads(raw)
    assert facteurs["Grand Pothos"]["familles"] == ["climat", "entretien", "lumiere", "meteo"]
    assert facteurs["Grand Pothos"]["entretien"] == ["arrosage"]
    assert facteurs["Kalanchoé"]["familles"] == ["lumiere", "saison", "meteo"]
    assert result["facteurs"] == facteurs
    assert result["candidat"] is True


def test_plants_outside_the_camera_room_have_no_light_factor(harness):
    store, spy, _client = harness
    now = datetime(2026, 12, 13, 18, 0, tzinfo=UTC)
    store.save_cycle(now, _states())
    inventory = Inventory(
        [
            Plant(
                id="ficus",
                nom="Ficus",
                espece="Ficus benjamina",
                piece="climate.bureau",
                exigences=PlantRequirements(),
                groupe="A",
            )
        ]
    )
    result = advice.generate_advice(
        load_settings(env_file=None),
        inventory,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        now=now,
    )
    _system, prompt = spy.calls[-1]
    assert "Lumière de la pièce" not in prompt
    assert result["facteurs"]["Ficus"]["lumiere"] is None
    assert result["candidat"] is False
