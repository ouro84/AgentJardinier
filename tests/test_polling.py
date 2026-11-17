"""Polling loop: tolerant cycles, continuity, daily purge (issue #5).

Zero network: respx serves the M0 fixtures; clock and sleep are injected so
tests run instantly and deterministically.
"""

import asyncio
import json
import logging
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pydantic import SecretStr

from agentjardinier.ha_client import HaClient
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import CycleState, RuntimeStatus
from agentjardinier.stores import InMemorySnapshotStore

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "http://192.0.2.10:8123"  # TEST-NET documentation address
T0 = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


def _load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _listing() -> list[dict]:
    decoy = {
        "entity_id": "sensor.decoy",
        "state": "42",
        "attributes": {},
        "last_updated": "2026-01-15T10:00:00.000000+00:00",
    }
    return [*_load("airzone_climate.json"), _load("weather_forecast_maison.json"), decoy]


class FakeClock:
    """Returns one tick per call, then repeats the last one."""

    def __init__(self, ticks: list[datetime]) -> None:
        self._ticks = ticks
        self._index = 0

    def __call__(self) -> datetime:
        tick = self._ticks[min(self._index, len(self._ticks) - 1)]
        self._index += 1
        return tick


def _make_loop(ticks: list[datetime], backoff: tuple[float, ...] = (0.0, 0.0)):
    store = InMemorySnapshotStore()
    runtime = RuntimeStatus()
    sleeps: list[float] = []

    async def instant_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        await asyncio.sleep(0)  # always yield, so loops stay cooperative

    loop = PollingLoop(
        client=HaClient(BASE_URL, SecretStr("ha-token-value")),
        store=store,
        runtime=runtime,
        retention_days=365,
        clock=FakeClock(ticks),
        sleep=instant_sleep,
        backoff_seconds=backoff,
    )
    return loop, store, runtime, sleeps


def _mock_listing(mock):
    # Register on the ACTIVE router (the `with respx.mock(...) as mock` one),
    # not on the global respx router.
    return mock.get(f"{BASE_URL}/api/states")


async def test_cycle_filters_registry_and_records_ok():
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=_listing())
        loop, store, runtime, _sleeps = _make_loop([T0])
        await loop.run_cycle()
    assert len(store.cycles) == 1
    cycle_at, states = store.cycles[0]
    assert cycle_at == T0
    assert len(states) == 5  # 4 climates + weather; decoy filtered out
    assert {s.entity_id for s in states} <= {
        "climate.salon",
        "climate.ch_parents",
        "climate.ch_bastien",
        "climate.bureau",
        "weather.forecast_maison",
    }
    assert runtime.last_cycle_state == CycleState.OK
    assert runtime.last_cycle_at == T0


async def test_missing_entity_is_logged_and_cycle_survives(caplog):
    listing = [s for s in _listing() if s["entity_id"] != "weather.forecast_maison"]
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=listing)
        loop, store, runtime, _sleeps = _make_loop([T0])
        with caplog.at_level(logging.WARNING, logger="agentjardinier.polling"):
            await loop.run_cycle()
    assert len(store.cycles[0][1]) == 4
    assert runtime.last_cycle_state == CycleState.OK
    assert "weather.forecast_maison" in caplog.text


async def test_unavailable_entity_is_stored_as_is():
    listing = [
        *_load("airzone_climate_unavailable.json"),  # climate.salon unavailable
        *_load("airzone_climate.json")[1:],  # the three other rooms
        _load("weather_forecast_maison.json"),
    ]
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=listing)
        loop, store, runtime, _sleeps = _make_loop([T0])
        await loop.run_cycle()
    salon = next(s for s in store.cycles[0][1] if s.entity_id == "climate.salon")
    assert salon.state == "unavailable"
    assert "current_temperature" not in salon.attributes
    assert runtime.last_cycle_state == CycleState.OK


async def test_auth_error_fails_cycle_without_retry():
    with respx.mock(assert_all_called=False) as mock:
        route = _mock_listing(mock).respond(401)
        loop, store, runtime, _sleeps = _make_loop([T0])
        await loop.run_cycle()
    assert route.call_count == 1  # config error: no retry this cycle
    assert store.cycles == []
    assert runtime.last_cycle_state == CycleState.ERROR
    assert runtime.last_cycle_at == T0


async def test_transient_errors_are_retried_then_cycle_succeeds():
    listing = _listing()
    with respx.mock(assert_all_called=False) as mock:
        route = _mock_listing(mock).mock(
            side_effect=[
                httpx.ConnectTimeout("a"),
                httpx.ConnectTimeout("b"),
                httpx.Response(200, json=listing),
            ]
        )
        loop, store, runtime, sleeps = _make_loop([T0], backoff=(1.0, 2.0))
        await loop.run_cycle()
    assert route.call_count == 3
    assert sleeps == [1.0, 2.0]
    assert len(store.cycles[0][1]) == 5
    assert runtime.last_cycle_state == CycleState.OK


async def test_persistent_failure_marks_cycle_ko():
    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom")

    with respx.mock(assert_all_called=False) as mock:
        route = _mock_listing(mock).mock(side_effect=raise_timeout)
        loop, store, runtime, sleeps = _make_loop([T0], backoff=(1.0, 2.0))
        await loop.run_cycle()
    assert route.call_count == 3  # 1 + 2 backoffs, then the cycle fails
    assert sleeps == [1.0, 2.0]
    assert store.cycles == []
    assert runtime.last_cycle_state == CycleState.ERROR


async def test_purge_runs_at_most_once_a_day():
    ticks = [T0, T0 + timedelta(hours=1), T0 + timedelta(hours=25)]
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=_listing())
        loop, store, runtime, _sleeps = _make_loop(ticks)
        await loop.run_cycle()  # purge #1
        await loop.run_cycle()  # same day: no purge
        await loop.run_cycle()  # next day: purge #2
    assert len(store.purge_calls) == 2
    assert store.purge_calls[0] == T0 - timedelta(days=365)
    assert store.purge_calls[1] == T0 + timedelta(hours=25) - timedelta(days=365)
    assert runtime.last_cycle_state == CycleState.OK


async def test_guarded_cycle_survives_store_crash(caplog):
    listing = _listing()
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=listing)
        loop, store, runtime, _sleeps = _make_loop([T0, T0])

        def broken_save(cycle_at, states):  # type: ignore[no-untyped-def]
            raise RuntimeError("disk full")

        store.save_cycle = broken_save  # type: ignore[method-assign]
        with caplog.at_level(logging.ERROR, logger="agentjardinier.polling"):
            await loop._run_cycle_guarded()
        assert runtime.last_cycle_state == CycleState.ERROR

        store.cycles = []
        del store.save_cycle  # restore the working implementation
        await loop._run_cycle_guarded()
        assert runtime.last_cycle_state == CycleState.OK
        assert len(store.cycles) == 1


async def test_run_forever_cycles_until_cancelled():
    with respx.mock(assert_all_called=False) as mock:
        _mock_listing(mock).respond(200, json=_listing())
        ticks = [T0 + timedelta(minutes=i) for i in range(50)]
        loop, store, _runtime, _sleeps = _make_loop(ticks)
        task = asyncio.create_task(loop.run_forever(0))
        await asyncio.sleep(0.05)
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        assert len(store.cycles) >= 1
