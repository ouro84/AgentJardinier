"""Read-only Home Assistant REST client (ADR 0005: GET only, no service calls).

One exception (ADR 0015): ``get_weather_forecast`` calls the pure-read service
``weather.get_forecasts``. It is the only method that POSTs and it refuses any
other service or entity domain, so a second service call needs this module and
the ADR changed.

Error taxonomy locked by arbitrage 6 (issue #5):

- ``HaConfigError``: HA answered 401/403 - token wrong or revoked. A
  configuration problem, not a transient one.
- ``HaUnavailableError``: timeout, connection refused, other HTTP failures -
  transient, worth retrying next cycle.

Errors carry status codes and exception type names only; response bodies are
never logged (no secret leak).
"""

from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr

DEFAULT_TIMEOUT_SECONDS = 10.0
# First camera_proxy call goes through the Netatmo cloud and may exceed 45 s
# (SPEC.md, Caméras Netatmo): a generous dedicated timeout.
CAMERA_TIMEOUT_SECONDS = 60.0
# The single service call allowed by ADR 0015 (pure read of the forecasts).
_FORECAST_SERVICE_PATH = "/api/services/weather/get_forecasts?return_response"


class HaClientError(Exception):
    """Base class for HA REST failures."""


class HaConfigError(HaClientError):
    """HA rejected our credentials (401/403): fix HA_TOKEN, not the network."""


class HaUnavailableError(HaClientError):
    """Transient HA failure: timeout, connection refused, unexpected status."""


class HaState(BaseModel):
    """One HA state object, kept as received (raw fidelity, arbitrage 4).

    Attributes stay a free-form dict: what HA reported is what we keep.
    ``state`` may be ``unavailable``/``unknown`` - the rules (#6) decide.
    """

    model_config = ConfigDict(extra="ignore")

    entity_id: str
    state: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    last_updated: str | None = None


class HaClient:
    """Async client for the three read endpoints used by the loop."""

    def __init__(
        self,
        base_url: str,
        token: SecretStr,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout_seconds = timeout_seconds

    async def get_all_states(self) -> list[HaState]:
        """``GET /api/states``: the full listing, filtered by the caller."""
        return await self._get_states("/api/states")

    async def get_state(self, entity_id: str) -> HaState:
        """``GET /api/states/{entity_id}``: a single state object."""
        states = await self._get_states(f"/api/states/{entity_id}")
        return states[0]

    async def get_camera_frame(self, entity_id: str) -> bytes:
        """``GET /api/camera_proxy/{entity_id}``: the current frame bytes."""
        response = await self._get(
            f"/api/camera_proxy/{entity_id}", CAMERA_TIMEOUT_SECONDS
        )
        return response.content

    async def get_weather_forecast(self, entity_id: str) -> list[dict[str, Any]]:
        """Hourly forecast of a ``weather.*`` entity (ADR 0015 exception).

        ``POST /api/services/weather/get_forecasts?return_response`` with
        ``type: hourly``: a pure read, nothing changes in HA. Returns the list
        of forecast entries as HA sent them; an unexpected shape is a transient
        failure (never guessed).
        """
        if not entity_id.startswith("weather."):
            raise ValueError("get_weather_forecast only serves weather.* entities")
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.post(
                    f"{self._base_url}{_FORECAST_SERVICE_PATH}",
                    headers=self._headers(),
                    json={"entity_id": entity_id, "type": "hourly"},
                )
        except httpx.HTTPError as exc:
            raise HaUnavailableError(
                f"HA request failed: {type(exc).__name__}"
            ) from exc
        if response.status_code in (401, 403):
            raise HaConfigError(f"HA returned {response.status_code}: check HA_TOKEN")
        if response.status_code != 200:
            raise HaUnavailableError(
                f"HA returned {response.status_code} for {_FORECAST_SERVICE_PATH}"
            )
        try:
            forecast = response.json()["service_response"][entity_id]["forecast"]
        except (ValueError, KeyError, TypeError) as exc:
            raise HaUnavailableError("HA forecast response has an unexpected shape") from exc
        if not isinstance(forecast, list):
            raise HaUnavailableError("HA forecast response has an unexpected shape")
        return [entry for entry in forecast if isinstance(entry, dict)]

    async def _get_states(self, path: str) -> list[HaState]:
        response = await self._get(path, self._timeout_seconds)
        payload = response.json()
        if isinstance(payload, dict):
            payload = [payload]
        return [HaState.model_validate(item) for item in payload]

    async def _get(self, path: str, timeout_seconds: float) -> httpx.Response:
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.get(
                    f"{self._base_url}{path}", headers=self._headers()
                )
        except httpx.HTTPError as exc:
            raise HaUnavailableError(
                f"HA request failed: {type(exc).__name__}"
            ) from exc
        if response.status_code in (401, 403):
            raise HaConfigError(
                f"HA returned {response.status_code}: check HA_TOKEN"
            )
        if response.status_code != 200:
            raise HaUnavailableError(
                f"HA returned {response.status_code} for {path}"
            )
        return response

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token.get_secret_value()}"}
