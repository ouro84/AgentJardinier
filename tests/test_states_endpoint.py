"""GET /states: the verdict surface over snapshots + rules (issues #6 and #4).

Zero network: the store is a real SQLite store on tmp_path, fed with the M0
fixtures; thresholds come from the shipped config/thresholds.yaml.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


def _fixture_states() -> list[HaState]:
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads(
        (FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8")
    )
    return [HaState.model_validate(obj) for obj in [*airzone, weather]]


@pytest.fixture
def harness(clean_env, tmp_path):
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
    app = create_app(settings, RuntimeStatus(), None, store, thresholds)
    client = TestClient(app)
    headers = {"Authorization": "Bearer api-token-value"}
    return store, client, headers


def test_states_is_503_before_first_snapshot(harness):
    _store, client, headers = harness
    response = client.get("/states", headers=headers)
    assert response.status_code == 503
    assert "snapshot" in response.json()["detail"]


def test_states_lists_rooms_with_computed_states(harness):
    store, client, headers = harness
    states = _fixture_states()
    # Make the salon dry (32 % < 40): one active state to observe on the surface.
    salon = next(s for s in states if s.entity_id == "climate.salon")
    salon.attributes["current_humidity"] = 32
    store.save_cycle(T0, states)

    response = client.get("/states", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["generated_at"]
    assert len(body["rooms"]) == 4

    salon_payload = next(r for r in body["rooms"] if r["entity_id"] == "climate.salon")
    assert salon_payload["label"] == "Salon"
    assert salon_payload["last_snapshot"] == T0.isoformat()
    assert salon_payload["measured"] is True
    assert salon_payload["measures"] == {"temperature": 21.4, "humidity": 32.0}
    assert salon_payload["states"]["ids"] == ["air_sec"]
    assert salon_payload["states"]["labels"] == ["air sec"]

    parents = next(r for r in body["rooms"] if r["entity_id"] == "climate.ch_parents")
    assert parents["states"]["ids"] == []  # 20.2 °C / 50 %: within the zone

    weather = body["weather"]
    assert weather["entity_id"] == "weather.forecast_maison"
    assert weather["last_snapshot"] == T0.isoformat()
    assert weather["measures"]["temperature"] == 18.3
    assert weather["measures"]["cloud_coverage"] == 60.0
    assert weather["states"] is None  # no weather states in M1 (arbitrage 2)


def test_missing_entity_shows_an_unmeasured_room(harness):
    store, client, headers = harness
    states = [
        s for s in _fixture_states() if s.entity_id != "weather.forecast_maison"
    ]
    store.save_cycle(T0, states)
    body = client.get("/states", headers=headers).json()
    weather = body["weather"]
    assert weather["last_snapshot"] is None
    assert weather["measures"] is None


def test_unavailable_room_shows_no_states(harness):
    store, client, headers = harness
    unavailable = json.loads(
        (FIXTURES / "airzone_climate_unavailable.json").read_text(encoding="utf-8")
    )
    states = [
        HaState.model_validate(unavailable[0]),
        *[
            s
            for s in _fixture_states()
            if s.entity_id not in ("climate.salon", "weather.forecast_maison")
        ],
    ]
    store.save_cycle(T0, states)
    body = client.get("/states", headers=headers).json()
    salon = next(r for r in body["rooms"] if r["entity_id"] == "climate.salon")
    assert salon["measured"] is False
    assert salon["measures"] == {"temperature": None, "humidity": None}
    assert salon["states"]["ids"] == []
    assert salon["last_snapshot"] == T0.isoformat()  # stored as-is (arbitrage 4)
