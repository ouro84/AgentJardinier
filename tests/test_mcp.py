"""MCP surface: seven tools over the same stores/rules (issues #12, #14, #25).

Zero network: the streamable-HTTP transport runs in-process through
TestClient (stateless JSON mode, lifespan entered), the LLM is
monkeypatched. Protocol exercised end to end: tools/list, tools/call,
401 without the bearer.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from agentjardinier import llm
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.llm import LlmResult
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

HEADERS = {
    "Authorization": "Bearer api-token-value",
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    # The SDK's transport security rejects non-localhost Hosts (DNS
    # rebinding guard); production requests come from Hermes on localhost.
    "Host": "localhost",
}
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


class _GenerateSpy:
    def __init__(self) -> None:
        self.text = "Conseil de test : une action, datée."
        self.link = "openrouter:google/gemma-4-31b-it:free"
        self.calls = 0

    def __call__(self, system, prompt, settings, *, transport=None):
        self.calls += 1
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
    now = datetime.now(UTC)
    store.save_cycle(
        now,
        [
            HaState(
                entity_id="climate.salon",
                state="idle",
                attributes={"current_temperature": 21.5, "current_humidity": 35},
            ),
            HaState(
                entity_id="weather.forecast_maison",
                state="cloudy",
                attributes={"temperature": 12.3, "humidity": 82},
            ),
        ],
    )
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(now - timedelta(days=14)).isoformat(),
    )
    app = create_app(
        settings,
        RuntimeStatus(),
        None,
        store,
        thresholds,
        _inventory(),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
    )
    # `with` runs the app lifespan: the MCP session manager starts.
    with TestClient(app) as client:
        yield store, spy, client


def _rpc_post(client, method, params=None, headers=None):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    return client.post("/mcp", json=payload, headers=headers or HEADERS)


def _result(response) -> dict:
    assert response.status_code == 200, response.text
    body = response.json()
    assert "error" not in body, body
    result = body["result"]
    if "structuredContent" in result:
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


def _call(client, name, arguments=None):
    response = _rpc_post(
        client, "tools/call", {"name": name, "arguments": arguments or {}}
    )
    return _result(response)


def test_requires_bearer(harness):
    _store, _spy, client = harness
    response = _rpc_post(
        client,
        "tools/list",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Host": "localhost",
        },
    )
    assert response.status_code == 401


def test_seven_tools_with_inventory_driven_descriptions(harness):
    _store, _spy, client = harness
    response = _rpc_post(client, "tools/list")
    assert response.status_code == 200
    tools = response.json()["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert names == {
        "get_states",
        "get_alerts",
        "get_pending_alerts",
        "get_advice",
        "declare_care",
        "get_history",
        "get_recap",
        "get_species_gaps",
        "write_species_fiche",
        "refuse_species_fiche",
        "rate",
        "get_evaluation",
        "report_incident",
    }
    by_name = {tool["name"]: tool for tool in tools}
    # Descriptions guide the Hermes LLM toward canonical plant names.
    assert "Grand Pothos" in by_name["declare_care"]["description"]
    assert "arrosage" in by_name["declare_care"]["description"]
    assert "Grand Pothos" in by_name["get_advice"]["description"]
    # The trigger tool documents its side effect (verdict #14).
    assert "EFFET DE BORD" in by_name["get_pending_alerts"]["description"]
    assert "get_alerts" in by_name["get_pending_alerts"]["description"]
    # The recap tool states its LLM latency for the job timeout (#25).
    assert "400 s" in by_name["get_recap"]["description"]
    # The rating tool never guesses the item (ADR 0010).
    assert "ne devine jamais" in by_name["rate"]["description"]


def test_get_states_mirrors_the_http_surface(harness):
    _store, _spy, client = harness
    payload = _call(client, "get_states")
    assert len(payload["rooms"]) == 4
    assert payload["weather"]["entity_id"] == "weather.forecast_maison"


def test_get_alerts_uses_resolved_thresholds(harness):
    _store, _spy, client = harness
    payload = _call(client, "get_alerts")
    ids = [plant["id"] for plant in payload["plantes"]]
    # Salon 35 % HR: dry for the pothos (air_sec 40), fine for the kalanchoe.
    assert ids == ["grand_pothos"]
    assert payload["plantes"][0]["etats"]["ids"] == ["air_sec"]
    assert "get_pending_alerts" in payload["note"]


def test_get_pending_alerts_records_and_silences(harness):
    store, _spy, client = harness
    payload = _call(client, "get_pending_alerts")
    # Salon 35 % HR: the pothos is dry. Its arrosage is 14 days old - the
    # exact repos frequency of group A: no retard. Weather 12.3 °C: no
    # consigne. November guidance: repos season (both plants), the pothos
    # all-year bouturage window, the kalanchoe photoperiod note (#26).
    assert [s["type"] for s in payload["sollicitations"]] == [
        "alerte_etat",
        "guidance",
        "guidance",
        "guidance",
        "guidance",
    ]
    assert payload["sollicitations"][0]["plante"] == "Grand Pothos"
    # Every relayed text ends with its reference (ADR 0010); the journal
    # keeps the bare text, the UI shows the reference apart.
    first = payload["sollicitations"][0]
    assert first["ref"] == "S1"
    assert first["texte"].endswith("\nréf. S1")
    assert store.recent_sollicitations()[-1]["texte"] == first["texte"].removesuffix("\nréf. S1")
    assert "un message par Sollicitation" in payload["note"]
    # Second call: silences run and the guidance keys are "already told".
    second = _call(client, "get_pending_alerts")
    assert second["sollicitations"] == []
    # Each job call is journaled, even with nothing to push (ADR 0010).
    calls = store.job_calls_since("2000-01-01")
    assert [c["tool"] for c in calls] == ["get_pending_alerts", "get_pending_alerts"]
    with store._engine.connect() as connection:
        count = connection.execute(
            text("SELECT COUNT(*) FROM sollicitations_log")
        ).scalar_one()
    assert count == 5


def test_declare_care_persists_canonically(harness):
    store, _spy, client = harness
    payload = _call(
        client,
        "declare_care",
        {"plante": "grand pothos", "type": "arrosage", "note": "Généreuse"},
    )
    assert payload["plante"] == "Grand Pothos"  # canonicalized (issue #9)
    with store._engine.connect() as connection:
        row = connection.execute(
            text("SELECT plante, type, note FROM declarations ORDER BY id DESC")
        ).first()
    assert row == ("Grand Pothos", "arrosage", "Généreuse")


def test_get_history_targets_one_plant(harness):
    _store, _spy, client = harness
    payload = _call(client, "get_history", {"plante": "Grand Pothos"})
    assert len(payload["declarations"]) == 1
    assert payload["declarations"][0]["type"] == "arrosage"
    assert payload["derniere_par_type"]["arrosage"]["date_declaree"]


def test_get_advice_generates_and_stores(harness):
    store, spy, client = harness
    payload = _call(client, "get_advice")
    assert payload["conseil"].startswith("Conseil de test")
    assert payload["ref"] == f"C{payload['id']}"
    assert payload["conseil"].endswith(f"\nréf. C{payload['id']}")
    assert payload["maillon"].startswith("openrouter:")
    assert spy.calls == 1
    with store._engine.connect() as connection:
        row = connection.execute(
            text("SELECT plante, maillon FROM advice_log ORDER BY id DESC")
        ).first()
    assert row[0] is None  # whole-inventory Conseil
    assert row[1].startswith("openrouter:")
    assert store.recent_advice(limit=1)[0]["origine"] == "demande"


def test_get_advice_unknown_plant_is_an_explicit_error(harness):
    _store, _spy, client = harness
    payload = _call(client, "get_advice", {"plante": "ficus_imaginaire"})
    assert "hors Inventaire" in payload["erreur"]


def test_get_advice_resolves_the_canonical_nom(harness):
    store, spy, client = harness
    payload = _call(client, "get_advice", {"plante": "Grand Pothos"})
    assert payload["conseil"].startswith("Conseil de test")
    assert payload["plante"] == "Grand Pothos"  # echoed on the canonical nom
    assert spy.calls == 1
    with store._engine.connect() as connection:
        row = connection.execute(
            text("SELECT plante FROM advice_log ORDER BY id DESC")
        ).first()
    assert row == ("Grand Pothos",)  # stored on the nom, never the raw key


def test_get_recap_returns_the_weekly_text(harness):
    store, spy, client = harness
    payload = _call(client, "get_recap")
    assert payload["texte"].startswith("Récap hebdo des plantes du ")
    assert payload["texte"].endswith(f"\nréf. {payload['ref']}")
    assert payload["conseil_inclus"] is True
    assert spy.calls == 1  # the recap's own conseil call (verdict #25)
    assert "relaye le texte du récap tel quel" in payload["note"]
    assert store.last_sollicitation_by_key(
        f"recap:{datetime.now(UTC).date().isoformat()}"
    ) is not None
    assert [c["tool"] for c in store.job_calls_since("2000-01-01")] == ["get_recap"]


def test_get_history_includes_salon_light_readings(harness):
    store, _spy, client = harness
    now = datetime.now(UTC)
    store.create_light_reading(now - timedelta(days=3), "naturelle", "above_horizon", 110.0, 60.0)
    store.create_light_reading(now - timedelta(hours=1), "artificielle", "below_horizon", 70.0, 40.0)
    payload = _call(client, "get_history")
    lumiere = payload["lumiere_salon"]
    assert lumiere["dernier"]["lumiere"] == "artificielle"
    assert lumiere["sur_24h"]["releves"] == 1
    assert lumiere["sur_7j"]["releves"] == 2
    assert lumiere["sur_7j"]["luminance_moyenne_eclairee"] == 90.0


# --- rate (ADR 0010): Hermes writes the Notation Arnaud gave in reply ---


def test_rate_records_a_hermes_notation(harness):
    store, _spy, client = harness
    pushed = _call(client, "get_pending_alerts")["sollicitations"][0]
    conseil = _call(client, "get_advice")
    done = _call(client, "rate", {"ref": f"réf. {pushed['ref']}", "note": "non_pertinent"})
    assert (done["ref"], done["note"], done["canal"]) == (pushed["ref"], "non_pertinent", "hermes")
    _call(
        client,
        "rate",
        {"ref": conseil["ref"], "note": "dangereux", "motif": "dosage d'engrais chiffré"},
    )
    latest = store.latest_notations("conseil", [conseil["id"]])[conseil["id"]]
    assert (latest["note"], latest["motif"], latest["canal"]) == (
        "dangereux",
        "dosage d'engrais chiffré",
        "hermes",
    )


def test_rate_errors_are_explicit(harness):
    store, _spy, client = harness
    pushed = _call(client, "get_pending_alerts")["sollicitations"][0]
    recap = _call(client, "get_recap")
    recap_conseil = store.recent_advice(limit=1)[0]["id"]
    assert "référence" in _call(client, "rate", {"ref": "le pothos", "note": "pertinent"})["erreur"]
    assert "inconnu" in _call(client, "rate", {"ref": "S999", "note": "pertinent"})["erreur"]
    assert "motif" in _call(client, "rate", {"ref": pushed["ref"], "note": "dangereux"})["erreur"]
    assert "récap" in _call(client, "rate", {"ref": f"C{recap_conseil}", "note": "pertinent"})["erreur"]
    # The recap itself is rated through its own reference.
    assert _call(client, "rate", {"ref": recap["ref"], "note": "pertinent"})["note"] == "pertinent"


def test_get_evaluation_before_the_period(harness):
    _store, _spy, client = harness
    payload = _call(client, "get_evaluation")
    assert payload["statut"] == "non_demarree"


# --- report_incident (ADR 0011): Arnaud declares what the app cannot see ---


def test_report_incident_records_a_hermes_declaration(harness):
    store, _spy, client = harness
    done = _call(client, "report_incident", {"detail": "Pas de récap dimanche"})
    assert done["canal"] == "hermes" and done["type"] == "declare"
    dated = _call(client, "report_incident", {"detail": "Telegram muet", "survenu_le": "2026-12-01"})
    assert dated["survenu_le"] == "2026-12-01T00:00:00+00:00"
    assert "description" in _call(client, "report_incident", {"detail": " "})["erreur"]
    declared = [r for r in store.incidents_since("2000-01-01") if r["type"] == "declare"]
    assert len(declared) == 2
