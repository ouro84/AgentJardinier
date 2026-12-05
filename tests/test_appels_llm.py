"""Journal of the app's LLM calls: the verdict's cost material (ADR 0011, #23).

Zero network: the cascade is stubbed or never reached; databases live in
pytest tmp_path.
"""

from datetime import UTC, datetime
from pathlib import Path

import sqlalchemy as sa

from agentjardinier import appels_llm
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.llm import LlmError, LlmResult, Trace

T0 = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def test_migration_creates_the_llm_calls_table(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        assert "appels_llm" in sa.inspect(connection).get_table_names()


def test_a_served_call_is_recorded_with_its_trace(tmp_path):
    store = _store(tmp_path)
    trace = Trace(
        maillon="zai:glm-4.7-flash",
        echecs=("openrouter:a: HTTP 429",),
        tokens_entree=118,
        tokens_sortie=35,
        duree_ms=2400,
    )
    result = LlmResult(text="Conseil", link="zai:glm-4.7-flash", trace=trace)
    appels_llm.enregistrer(store, appels_llm.CONSEIL_DEMANDE, result, now=T0)
    assert store.llm_calls_since("2026-12-01") == [
        {
            "usage": "conseil_demande",
            "maillon": "zai:glm-4.7-flash",
            "echecs": ["openrouter:a: HTTP 429"],
            "tokens_entree": 118,
            "tokens_sortie": 35,
            "duree_ms": 2400,
            "appele_le": T0.isoformat(),
        }
    ]


def test_an_exhausted_call_is_recorded_without_a_winner(tmp_path):
    store = _store(tmp_path)
    error = LlmError("All LLM links failed")
    error.trace = Trace(None, ("a: HTTP 429", "b: HTTP 503"), None, None, 900)
    appels_llm.enregistrer(store, appels_llm.CONSEIL_RECAP, error, now=T0)
    row = store.llm_calls_since("2026-12-01")[0]
    assert row["usage"] == "conseil_recap"
    assert row["maillon"] is None and row["echecs"] == ["a: HTTP 429", "b: HTTP 503"]


def test_a_result_without_trace_keeps_its_link(tmp_path):
    store = _store(tmp_path)
    appels_llm.enregistrer(store, appels_llm.VISION, LlmResult(text="x", link="google:g"), now=T0)
    row = store.llm_calls_since("2026-12-01")[0]
    assert row["maillon"] == "google:g" and row["echecs"] == []
    assert row["tokens_entree"] is None and row["duree_ms"] is None


def test_recording_never_raises():
    class Broken:
        def create_llm_call(self, **_kwargs):
            raise RuntimeError("disk full")

    appels_llm.enregistrer(Broken(), appels_llm.VISION, LlmResult(text="x", link="g"), now=T0)
    appels_llm.enregistrer(None, appels_llm.VISION, LlmResult(text="x", link="g"), now=T0)


def test_usage_of_an_advice_follows_its_origin():
    assert appels_llm.usage_conseil("demande") == "conseil_demande"
    assert appels_llm.usage_conseil("recap") == "conseil_recap"
