"""Forecast summary and the one service call of ADR 0015.

Zero network: respx serves the measured ``weather.get_forecasts`` response
(2026-12-08, SPEC.md) and the polling clock is injected.
"""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import respx
from pydantic import SecretStr

from agentjardinier.forecast import summarize
from agentjardinier.ha_client import (
    HaClient,
    HaConfigError,
    HaUnavailableError,
)
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import CycleState, RuntimeStatus
from agentjardinier.sources import FORECAST_ENTITY
from agentjardinier.stores import InMemorySnapshotStore

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "http://192.0.2.10:8123"
SERVICE_URL = f"{BASE_URL}/api/services/weather/get_forecasts"
NOW = datetime(2026, 12, 8, 14, 20, tzinfo=UTC)  # the hour of the measure


def _response() -> dict:
    return json.loads(
        (FIXTURES / "weather_get_forecasts_hourly.json").read_text(encoding="utf-8")
    )


def _entries() -> list[dict]:
    return _response()["service_response"]["weather.forecast_maison"]["forecast"]


def _hours(count: int, **fields) -> list[dict]:
    """``count`` synthetic hourly entries starting at the current hour."""
    start = NOW.replace(minute=0)
    return [
        {
            "datetime": (start + timedelta(hours=h)).isoformat(),
            "condition": "cloudy",
            "temperature": 8.0,
            "wind_speed": 10.0,
            "precipitation": 0.0,
            **fields,
        }
        for h in range(count)
    ]


# --- summarize ----------------------------------------------------------------


def test_summary_of_the_measured_response():
    summary = summarize(_entries(), NOW)
    assert summary["horizon_h"] == 48
    assert summary["temperature_min"] == min(e["temperature"] for e in _entries())
    assert summary["vent_max_kmh_24h"] == max(
        e["wind_speed"] for e in _entries()[:24]
    )
    assert summary["pluie_mm_24h"] == pytest.approx(
        sum(e["precipitation"] for e in _entries()[:24]), abs=0.05
    )
    assert summary["orage_grele_24h"] is None  # cloudy / rainy only on 2026-12-08


def test_the_minimum_looks_at_the_whole_48_hours_and_says_when():
    entries = _hours(48)
    entries[40]["temperature"] = -3.5
    summary = summarize(entries, NOW)
    assert summary["temperature_min"] == -3.5
    assert summary["temperature_min_datetime"] == entries[40]["datetime"]


def test_wind_rain_and_storm_only_count_the_next_24_hours():
    entries = _hours(48)
    entries[30].update(wind_speed=90.0, precipitation=12.0, condition="hail")
    summary = summarize(entries, NOW)
    assert summary["vent_max_kmh_24h"] == 10.0
    assert summary["pluie_mm_24h"] == 0.0
    assert summary["orage_grele_24h"] is None
    entries[5].update(wind_speed=65.0, precipitation=2.5, condition="lightning-rainy")
    entries[6].update(precipitation=1.0)
    summary = summarize(entries, NOW)
    assert summary["vent_max_kmh_24h"] == 65.0
    assert summary["pluie_mm_24h"] == 3.5
    assert summary["orage_grele_24h"] == "lightning-rainy"
    assert summary["orage_grele_datetime"] == entries[5]["datetime"]


def test_the_hour_that_began_before_now_still_counts_but_past_hours_do_not():
    entries = _hours(3)
    past = {**entries[0], "datetime": (NOW - timedelta(hours=3)).isoformat(), "temperature": -20.0}
    summary = summarize([past, *entries], NOW)
    assert summary["temperature_min"] == 8.0  # the 3 h old entry is out
    assert summary["horizon_h"] == 3


@pytest.mark.parametrize(
    "bad",
    [
        {"datetime": "pas une date", "temperature": -50.0},
        {"temperature": -50.0},
        {"datetime": 12, "temperature": -50.0},
    ],
)
def test_entries_without_a_usable_datetime_are_ignored(bad):
    summary = summarize([bad, *_hours(2)], NOW)
    assert summary["temperature_min"] == 8.0 and summary["horizon_h"] == 2


def test_non_numeric_values_are_skipped_never_guessed():
    entries = _hours(2, temperature="n/a", wind_speed=True, precipitation=None)
    summary = summarize(entries, NOW)
    assert summary["temperature_min"] is None
    assert summary["temperature_min_datetime"] is None
    assert summary["vent_max_kmh_24h"] is None
    assert summary["pluie_mm_24h"] == 0.0


def test_no_usable_entry_means_no_summary():
    assert summarize([], NOW) is None
    assert summarize(_hours(2), NOW + timedelta(days=5)) is None


def test_naive_datetimes_are_read_as_utc():
    entries = _hours(2)
    for entry in entries:
        entry["datetime"] = entry["datetime"].replace("+00:00", "")
    assert summarize(entries, NOW)["horizon_h"] == 2


# --- the client's single service call -------------------------------------------


def _client() -> HaClient:
    return HaClient(BASE_URL, SecretStr("ha-token-value"))


async def test_client_posts_the_pure_read_service_and_unwraps_the_forecast():
    with respx.mock(assert_all_called=True) as mock:
        route = mock.post(SERVICE_URL).respond(200, json=_response())
        entries = await _client().get_weather_forecast("weather.forecast_maison")
    assert len(entries) == 48 and entries[0]["condition"] == "cloudy"
    request = route.calls.last.request
    assert request.url.query == b"return_response"
    assert json.loads(request.content) == {
        "entity_id": "weather.forecast_maison",
        "type": "hourly",
    }
    assert request.headers["Authorization"] == "Bearer ha-token-value"


@pytest.mark.parametrize(
    "entity_id", ["light.salon", "climate.salon", "weather", "sensor.weather.x"]
)
async def test_client_refuses_anything_but_a_weather_entity(entity_id):
    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(SERVICE_URL).respond(200, json=_response())
        with pytest.raises(ValueError, match="weather"):
            await _client().get_weather_forecast(entity_id)
    assert not route.called


@pytest.mark.parametrize("status", [401, 403])
async def test_client_maps_a_rejected_token_to_a_config_error(status):
    with respx.mock(assert_all_called=False) as mock:
        mock.post(SERVICE_URL).respond(status)
        with pytest.raises(HaConfigError):
            await _client().get_weather_forecast("weather.forecast_maison")


@pytest.mark.parametrize(
    "outcome",
    [
        httpx.Response(500),
        httpx.Response(404),
        httpx.Response(200, json={"service_response": {}}),
        httpx.Response(200, json={"service_response": {"weather.forecast_maison": {"forecast": "x"}}}),
        httpx.Response(200, json=[]),
        httpx.Response(200, content=b"not json"),
        httpx.ConnectError("boom"),
    ],
)
async def test_client_maps_everything_else_to_a_transient_error(outcome):
    with respx.mock(assert_all_called=False) as mock:
        mock.post(SERVICE_URL).mock(
            side_effect=outcome if isinstance(outcome, Exception) else None,
            return_value=None if isinstance(outcome, Exception) else outcome,
        )
        with pytest.raises(HaUnavailableError):
            await _client().get_weather_forecast("weather.forecast_maison")


async def test_client_errors_never_carry_the_response_body_or_token():
    with respx.mock(assert_all_called=False) as mock:
        mock.post(SERVICE_URL).respond(500, text="secret-body ha-token-value")
        with pytest.raises(HaUnavailableError) as excinfo:
            await _client().get_weather_forecast("weather.forecast_maison")
    assert "secret-body" not in str(excinfo.value)
    assert "ha-token-value" not in str(excinfo.value)


# --- polling stores the summary, never fails on it -------------------------------


def _listing() -> list[dict]:
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads(
        (FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8")
    )
    return [*airzone, weather]


def _loop():
    store = InMemorySnapshotStore()
    runtime = RuntimeStatus()

    async def no_sleep(_seconds: float) -> None:
        return None

    loop = PollingLoop(
        client=_client(),
        store=store,
        runtime=runtime,
        retention_days=365,
        clock=lambda: NOW,
        sleep=no_sleep,
        backoff_seconds=(0.0, 0.0),
    )
    return loop, store, runtime


async def test_cycle_stores_the_forecast_summary_with_the_sources_in_one_write():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=_listing())
        mock.post(SERVICE_URL).respond(200, json=_response())
        loop, store, runtime = _loop()
        await loop.run_cycle()
    assert len(store.cycles) == 1
    states = {s.entity_id: s for s in store.cycles[0][1]}
    summary = states[FORECAST_ENTITY]
    assert summary.state == "ok"
    # The forecast summary plus the last observed rain (none in the fixture
    # weather state), which the polling adds from the store.
    assert summary.attributes == {**summarize(_entries(), NOW), "pluie_observee_le": None}
    assert "forecast" not in summary.attributes  # the raw response is never kept
    assert runtime.last_cycle_state == CycleState.OK


@pytest.mark.parametrize(
    "outcome",
    [httpx.Response(500), httpx.Response(401), httpx.Response(200, json={"service_response": {}}),
     httpx.ConnectError("boom")],
)
async def test_a_failing_forecast_never_fails_the_cycle(outcome):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=_listing())
        mock.post(SERVICE_URL).mock(
            side_effect=outcome if isinstance(outcome, Exception) else None,
            return_value=None if isinstance(outcome, Exception) else outcome,
        )
        loop, store, runtime = _loop()
        await loop.run_cycle()
    assert FORECAST_ENTITY not in {s.entity_id for s in store.cycles[0][1]}
    assert len(store.cycles[0][1]) == 5  # the Sources are stored as before
    assert runtime.last_cycle_state == CycleState.OK
    assert store.incidents == []  # a forecast failure is not an Incident


async def test_no_forecast_call_when_the_weather_source_is_unusable():
    listing = copy.deepcopy(_listing())
    for item in listing:
        if item["entity_id"] == "weather.forecast_maison":
            item["state"] = "unavailable"
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=listing)
        route = mock.post(SERVICE_URL).respond(200, json=_response())
        loop, store, _runtime = _loop()
        await loop.run_cycle()
    assert not route.called
    assert FORECAST_ENTITY not in {s.entity_id for s in store.cycles[0][1]}
