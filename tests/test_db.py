"""SQLite store: Alembic schema, snapshots, purge, declarations (issue #7).

Zero network; databases live in pytest tmp_path.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa

from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def _state(entity_id: str, state: str, attributes: dict) -> HaState:
    return HaState(
        entity_id=entity_id,
        state=state,
        attributes=attributes,
        last_updated="2026-01-15T10:00:00.000000+00:00",
    )


def test_migrate_creates_schema_and_is_idempotent(tmp_path):
    store = _store(tmp_path)
    store.migrate()  # second run at head: no-op, no error
    with store._engine.connect() as connection:
        names = set(sa.inspect(connection).get_table_names())
    assert {"snapshots", "declarations"} <= names


def test_save_cycle_writes_rows_with_utc_iso_and_full_attributes(tmp_path):
    store = _store(tmp_path)
    states = [
        _state(
            "climate.salon",
            "heat",
            {"current_temperature": 21.4, "current_humidity": 48},
        ),
        _state("weather.forecast_maison", "cloudy", {"cloud_coverage": 60.0}),
    ]
    store.save_cycle(T0, states)
    latest = store.latest_per_entity()
    assert set(latest) == {"climate.salon", "weather.forecast_maison"}
    horodatage, state, attributes = latest["climate.salon"]
    assert horodatage == T0.isoformat()
    assert state == "heat"
    assert attributes == {"current_temperature": 21.4, "current_humidity": 48}
    json.dumps(attributes, ensure_ascii=False)  # stored text round-trips as JSON


def test_latest_per_entity_keeps_last_cycle(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "heat", {})])
    later = T0 + timedelta(hours=1)
    store.save_cycle(later, [_state("climate.salon", "idle", {"current_temperature": 20.0})])
    horodatage, state, attributes = store.latest_per_entity()["climate.salon"]
    assert horodatage == later.isoformat()
    assert state == "idle"
    assert attributes == {"current_temperature": 20.0}


def test_unavailable_state_is_stored_as_is(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "unavailable", {"friendly_name": "Salon"})])
    _horodatage, state, attributes = store.latest_per_entity()["climate.salon"]
    assert state == "unavailable"
    assert attributes == {"friendly_name": "Salon"}


def test_purge_before_removes_only_older_snapshots(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "heat", {})])
    store.save_cycle(T0 + timedelta(hours=1), [_state("climate.salon", "idle", {})])
    removed = store.purge_before(T0 + timedelta(minutes=30))
    assert removed == 1
    horodatage, _state_value, _attributes = store.latest_per_entity()["climate.salon"]
    assert horodatage == (T0 + timedelta(hours=1)).isoformat()


def test_wal_mode_is_enabled(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        mode = connection.execute(sa.text("PRAGMA journal_mode")).scalar()
    assert mode == "wal"


def test_declaration_roundtrip_with_distinct_receipt_time(tmp_path):
    store = _store(tmp_path)
    declared = datetime(2026, 1, 15, 9, 30, tzinfo=UTC)
    declaration_id = store.create_declaration(
        "pothos", "arrosage", declared.isoformat(), note="Généreuse"
    )
    assert declaration_id >= 1
    with store._engine.connect() as connection:
        row = connection.execute(
            sa.text("SELECT plante, type, date_declaree, note, recu_le FROM declarations")
        ).one()
    plante, type_, date_declaree, note, recu_le = row
    assert plante == "pothos"
    assert type_ == "arrosage"
    assert date_declaree == declared.isoformat()
    assert note == "Généreuse"
    assert recu_le  # server receipt filled


def test_declaration_type_is_free_in_schema(tmp_path):
    store = _store(tmp_path)
    store.create_declaration("ficus", "arrosage", T0.isoformat())
    store.create_declaration("ficus", "type_nouveau_pas_encore_documente", T0.isoformat())
    with store._engine.connect() as connection:
        count = connection.execute(sa.text("SELECT COUNT(*) FROM declarations")).scalar()
    assert count == 2  # no enum constraint: extending costs no migration (PRD F3)
