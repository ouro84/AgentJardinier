"""Incidents written by the app itself (ADR 0011, issue #23).

Zero network: respx serves HA and the Hermes webhook; databases live in
pytest tmp_path.
"""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import respx
import sqlalchemy as sa
from fastapi.testclient import TestClient
from pydantic import SecretStr

from agentjardinier import hermes_wake, incidents
from agentjardinier.app import create_app
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaClient
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.stores import InMemorySnapshotStore

BASE_URL = "http://192.0.2.10:8123"  # TEST-NET documentation address
WEBHOOK = "http://127.0.0.1:8644/webhooks/jardinier-fiches"
T0 = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def _env(clean_env, webhook: bool = True) -> None:
    clean_env.setenv("HA_BASE_URL", BASE_URL)
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    if webhook:
        clean_env.setenv("HERMES_WEBHOOK_URL", WEBHOOK)
        clean_env.setenv("HERMES_WEBHOOK_SECRET", "webhook-secret-value")


# --- Store ---------------------------------------------------------------


def test_migration_creates_the_incidents_table(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        assert "incidents" in sa.inspect(connection).get_table_names()


def test_incident_roundtrip_oldest_first(tmp_path):
    store = _store(tmp_path)
    store.create_incident(
        type_="demarrage",
        source="app",
        canal="app",
        detail="version 0.1.0",
        survenu_le="2026-12-06T11:00:00+00:00",
        enregistre_le="2026-12-06T11:00:00+00:00",
    )
    store.create_incident(
        type_="cycle_ha",
        source="app",
        canal="app",
        detail="HA indisponible",
        survenu_le="2026-12-06T10:00:00+00:00",
        enregistre_le="2026-12-06T10:00:01+00:00",
    )
    rows = store.incidents_since("2026-12-06T00:00:00+00:00")
    assert [r["type"] for r in rows] == ["cycle_ha", "demarrage"]
    assert rows[0]["source"] == "app" and rows[0]["detail"] == "HA indisponible"
    assert store.incidents_since("2026-12-06T10:30:00+00:00")[0]["type"] == "demarrage"


def test_record_never_raises():
    class Broken:
        def create_incident(self, **_kwargs):
            raise RuntimeError("disk full")

    incidents.enregistrer(Broken(), "cycle_ha", "HA indisponible", now=T0)
    incidents.enregistrer(None, "cycle_ha", "HA indisponible", now=T0)


def test_record_writes_an_app_incident():
    store = InMemorySnapshotStore()
    incidents.enregistrer(store, "cascade_llm", "Conseil (demande) : tout a échoué", now=T0)
    assert store.incidents == [
        {
            "type": "cascade_llm",
            "source": "app",
            "canal": "app",
            "detail": "Conseil (demande) : tout a échoué",
            "survenu_le": T0.isoformat(),
            "enregistre_le": T0.isoformat(),
        }
    ]


# --- Polling -------------------------------------------------------------


def _loop(store: InMemorySnapshotStore) -> PollingLoop:
    async def no_sleep(_seconds: float) -> None:
        return None

    return PollingLoop(
        client=HaClient(BASE_URL, SecretStr("test-token")),
        store=store,
        runtime=RuntimeStatus(),
        retention_days=30,
        clock=lambda: T0,
        sleep=no_sleep,
        backoff_seconds=(0.0, 0.0),
    )


async def test_rejected_token_is_a_cycle_incident():
    store = InMemorySnapshotStore()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(401)
        await _loop(store).run_cycle()
    assert [i["type"] for i in store.incidents] == ["cycle_ha"]
    assert "401/403" in store.incidents[0]["detail"]
    assert store.incidents[0]["survenu_le"] == T0.isoformat()


async def test_unreachable_ha_is_a_cycle_incident():
    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom")

    store = InMemorySnapshotStore()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").mock(side_effect=raise_timeout)
        await _loop(store).run_cycle()
    assert [i["type"] for i in store.incidents] == ["cycle_ha"]
    assert "3 tentatives" in store.incidents[0]["detail"]


async def test_unexpected_cycle_error_is_an_incident():
    store = InMemorySnapshotStore()

    def crash(*_args):
        raise RuntimeError("disk full")

    store.save_cycle = crash  # type: ignore[method-assign]
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=[])
        await _loop(store)._run_cycle_guarded()
    assert [i["type"] for i in store.incidents] == ["cycle_ha"]
    assert "RuntimeError" in store.incidents[0]["detail"]


async def test_a_good_cycle_writes_no_incident():
    store = InMemorySnapshotStore()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=[])
        await _loop(store).run_cycle()
    assert store.incidents == []


# --- Hermes wake-up ------------------------------------------------------


def test_refused_wake_up_is_an_incident(clean_env, tmp_path):
    _env(clean_env)
    store = _store(tmp_path)
    with respx.mock() as mock:
        mock.post(WEBHOOK).respond(500)
        assert hermes_wake.reveiller(
            load_settings(env_file=None), "ebauche", "Peperomia obtusifolia", store=store
        ) is False
    rows = store.incidents_since("2000-01-01")
    assert [r["type"] for r in rows] == ["reveil_hermes"]
    assert "HTTP 500" in rows[0]["detail"] and "Peperomia obtusifolia" in rows[0]["detail"]


def test_unreachable_hermes_is_an_incident(clean_env, tmp_path):
    _env(clean_env)
    store = _store(tmp_path)
    with respx.mock() as mock:
        mock.post(WEBHOOK).mock(side_effect=httpx.ConnectError("refused"))
        hermes_wake.reveiller(load_settings(env_file=None), "refus", "Ficus elastica", store=store)
    rows = store.incidents_since("2000-01-01")
    assert [r["type"] for r in rows] == ["reveil_hermes"]
    assert "ConnectError" in rows[0]["detail"]


def test_wake_up_off_or_accepted_writes_no_incident(clean_env, tmp_path):
    store = _store(tmp_path)
    _env(clean_env, webhook=False)
    hermes_wake.reveiller(load_settings(env_file=None), "ebauche", "Ficus elastica", store=store)
    _env(clean_env)
    with respx.mock() as mock:
        mock.post(WEBHOOK).respond(202)
        hermes_wake.reveiller(load_settings(env_file=None), "ebauche", "Ficus elastica", store=store)
    assert store.incidents_since("2000-01-01") == []


# --- Start-up ------------------------------------------------------------


def test_app_start_is_an_incident(clean_env, tmp_path):
    _env(clean_env)
    store = _store(tmp_path)
    app = create_app(load_settings(env_file=None), RuntimeStatus(), None, store)
    with TestClient(app):
        pass
    rows = store.incidents_since("2000-01-01")
    assert [r["type"] for r in rows] == ["demarrage"]
    assert rows[0]["detail"].startswith("version ")
