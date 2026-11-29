"""HA REST client: respx-mocked, zero network, fixtures M0 (issue #5).

Read-only proof: only GET routes are registered; the Authorization header
carries the token (never the URL, never a log line).
"""

import json
from pathlib import Path

import httpx
import pytest
import respx
from pydantic import SecretStr

from agentjardinier.ha_client import HaClient, HaConfigError, HaState, HaUnavailableError

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "http://192.0.2.10:8123"  # TEST-NET documentation address


def _load(name: str) -> dict | list:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _listing() -> list[dict]:
    """Full /api/states shape: M0 fixtures + one decoy outside the registry."""
    decoy = {
        "entity_id": "sensor.decoy",
        "state": "42",
        "attributes": {"unit_of_measurement": "x"},
        "last_changed": "2026-01-15T10:00:00.000000+00:00",
        "last_reported": "2026-01-15T10:00:00.000000+00:00",
        "last_updated": "2026-01-15T10:00:00.000000+00:00",
        "context": {"id": "01JZF1X7QW3RTYVBNM8KHC2DPZ", "parent_id": None, "user_id": None},
    }
    return [*airzone_states(), _load("weather_forecast_maison.json"), decoy]


def airzone_states() -> list[dict]:
    return _load("airzone_climate.json")  # type: ignore[return-value]


def _client() -> HaClient:
    return HaClient(BASE_URL, SecretStr("ha-token-value"))


async def test_get_all_states_parses_listing():
    with respx.mock(assert_all_called=False) as mock:
        route = mock.get(f"{BASE_URL}/api/states").respond(200, json=_listing())
        states = await _client().get_all_states()
    assert route.called
    assert len(states) == 6
    assert all(isinstance(state, HaState) for state in states)
    entity_ids = {state.entity_id for state in states}
    assert "climate.salon" in entity_ids
    assert "weather.forecast_maison" in entity_ids
    salon = next(s for s in states if s.entity_id == "climate.salon")
    assert salon.state == "heat"
    assert salon.attributes["current_temperature"] == 21.4
    assert salon.attributes["current_humidity"] == 48


async def test_request_is_get_with_bearer_token():
    with respx.mock(assert_all_called=False) as mock:
        route = mock.get(f"{BASE_URL}/api/states").respond(200, json=_listing())
        await _client().get_all_states()
    request = route.calls.last.request
    assert request.method == "GET"
    assert request.headers["Authorization"] == "Bearer ha-token-value"
    assert "ha-token-value" not in str(request.url)


async def test_get_state_returns_single_object():
    weather = _load("weather_forecast_maison.json")
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states/weather.forecast_maison").respond(
            200, json=weather
        )
        state = await _client().get_state("weather.forecast_maison")
    assert state.entity_id == "weather.forecast_maison"
    assert state.state == "cloudy"
    assert state.attributes["cloud_coverage"] == 60.0
    assert state.attributes["uv_index"] == 3.5


@pytest.mark.parametrize("status", [401, 403])
async def test_auth_failures_are_config_errors(status):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(status, json={"message": "Invalid password"})
        with pytest.raises(HaConfigError):
            await _client().get_all_states()


async def test_server_error_is_unavailable():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(500)
        with pytest.raises(HaUnavailableError):
            await _client().get_all_states()


async def test_connection_timeout_is_unavailable():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").side_effect = httpx.ConnectTimeout("boom")
        with pytest.raises(HaUnavailableError):
            await _client().get_all_states()


async def test_missing_entity_is_unavailable():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states/climate.gone").respond(404)
        with pytest.raises(HaUnavailableError):
            await _client().get_state("climate.gone")


async def test_timeout_constant_is_explicit():
    assert HaClient(BASE_URL, SecretStr("t"))._timeout_seconds == 10.0


# --- camera_proxy (M4, issue #20): the frame bytes, read-only GET ---------

FRAME_PATH = "/api/camera_proxy/camera.kamera_salon"


async def test_get_camera_frame_returns_jpeg_bytes():
    frame = (FIXTURES / "kamera_salon_frame_color.jpg").read_bytes()
    with respx.mock(assert_all_called=False) as mock:
        route = mock.get(f"{BASE_URL}{FRAME_PATH}").respond(
            200, content=frame, headers={"content-type": "image/jpeg"}
        )
        data = await _client().get_camera_frame("camera.kamera_salon")
    assert data == frame
    assert route.calls.last.request.headers["Authorization"] == "Bearer ha-token-value"


async def test_get_camera_frame_401_is_config_error():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}{FRAME_PATH}").respond(401)
        with pytest.raises(HaConfigError):
            await _client().get_camera_frame("camera.kamera_salon")


async def test_get_camera_frame_500_is_unavailable():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}{FRAME_PATH}").respond(500)
        with pytest.raises(HaUnavailableError):
            await _client().get_camera_frame("camera.kamera_salon")


async def test_get_camera_frame_timeout_is_unavailable():
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}{FRAME_PATH}").mock(side_effect=httpx.ReadTimeout("slow"))
        with pytest.raises(HaUnavailableError):
            await _client().get_camera_frame("camera.kamera_salon")
