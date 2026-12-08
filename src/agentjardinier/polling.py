"""Polling loop: one HA listing per cycle, tolerant, never crashes.

Locked verdicts (issue #5, arbitrage 6; verdict M1: continuity):

- One ``GET /api/states`` per cycle, filtered client-side on the Sources
  registry; an entity absent from the listing is simply missing this cycle
  (logged, no crash).
- Continuity over perfection: a failed cycle is logged and ``/health`` goes
  KO with a timestamp; the next cycle retries. 401/403 is a configuration
  error (no retry), anything else is transient (3 attempts, short backoff).
- Entities reported ``unavailable``/``unknown`` are stored as-is (raw truth,
  arbitrage 4); the states rules (#6) will yield nothing for them.
- Retention purge runs at most once a day inside the cycle (arbitrage 4).
- Relevé lumière (M4, issue #20): after the snapshots, one ``camera_proxy``
  frame is analysed in memory and dropped; ``sun.sun`` and the camera state
  come from the same listing. Any failure yields an ``indisponible`` reading
  and never fails the cycle (Mode dégradé).
- Prévisions (ADR 0015, #123): after the snapshots, one ``weather.get_forecasts``
  call (the only service call allowed) is summarised and stored as a pseudo
  entity. Any failure only logs: the forecast States are absent this cycle,
  the current ones stay computed.
- Incidents (ADR 0011, #23): a failed cycle (token rejected, HA unavailable
  after the attempts, unexpected error) is journalled; never the camera.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime, timedelta

from agentjardinier import incidents
from agentjardinier.forecast import RAIN_LOOKBACK_DAYS, RAIN_STATES, summarize
from agentjardinier.ha_client import HaClient, HaClientError, HaConfigError, HaState
from agentjardinier.light import FrameAnalysis, FrameError, analyze_frame, classify
from agentjardinier.runtime import CycleState, RuntimeStatus
from agentjardinier.sources import (
    FORECAST_ENTITY,
    IMAGE_SOURCE,
    SOURCE_ENTITY_IDS,
    SUN_ENTITY,
    WEATHER_ENTITY,
)
from agentjardinier.stores import SnapshotStore
from agentjardinier.thresholds import MeteoThresholds

logger = logging.getLogger(__name__)

BACKOFF_SECONDS: tuple[float, ...] = (10.0, 30.0)
PURGE_INTERVAL = timedelta(days=1)


class PollingLoop:
    """Fetches HA sources on a fixed cadence and hands them to the store."""

    def __init__(
        self,
        client: HaClient,
        store: SnapshotStore,
        runtime: RuntimeStatus,
        retention_days: int,
        clock: Callable[[], datetime] | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        backoff_seconds: Sequence[float] = BACKOFF_SECONDS,
        meteo: MeteoThresholds | None = None,
    ) -> None:
        self._client = client
        self._meteo = meteo or MeteoThresholds()
        self._store = store
        self._runtime = runtime
        self._retention_days = retention_days
        self._clock = clock or (lambda: datetime.now(UTC))
        self._sleep = sleep or asyncio.sleep
        self._backoff_seconds = tuple(backoff_seconds)
        self._last_purge_at: datetime | None = None

    async def run_forever(self, interval_seconds: float) -> None:
        """Run cycles forever; the task is cancelled by the app lifespan."""
        while True:
            await self._run_cycle_guarded()
            await self._sleep(interval_seconds)

    async def run_cycle(self) -> None:
        """One polling cycle: fetch, filter, store, maybe purge."""
        cycle_at = self._clock()
        states = await self._fetch_states(cycle_at)
        if states is None:
            self._runtime.record_cycle(CycleState.ERROR, cycle_at)
            return
        retained = [state for state in states if state.entity_id in SOURCE_ENTITY_IDS]
        sun = next((s for s in states if s.entity_id == SUN_ENTITY), None)
        if sun is not None:
            # Only the sun's position is kept (estimated-room orientation term,
            # ADR 0013); its dawn/dusk times would betray where the home is.
            retained.append(
                sun.model_copy(
                    update={
                        "attributes": {
                            k: v
                            for k, v in sun.attributes.items()
                            if k in ("azimuth", "elevation")
                        }
                    }
                )
            )
        forecast = await self._forecast_state(cycle_at, states)
        if forecast is not None:
            retained.append(forecast)  # same write as the Sources: one per cycle
        try:
            self._store.save_cycle(cycle_at, retained)
        except Exception:
            self._runtime.database = "ko"
            logger.exception("Snapshot persistence failed this cycle.")
            raise
        self._runtime.database = "ok"
        seen = {state.entity_id for state in retained}
        for entity_id in SOURCE_ENTITY_IDS - seen:
            logger.warning(
                "Entity %s missing from the HA listing this cycle", entity_id
            )
        logger.info(
            "Cycle stored %d source states at %s",
            len(retained),
            cycle_at.isoformat(),
        )
        self._maybe_purge(cycle_at)
        await self._record_light(cycle_at, states)
        self._runtime.record_cycle(CycleState.OK, cycle_at)

    async def _forecast_state(
        self, cycle_at: datetime, states: list[HaState]
    ) -> HaState | None:
        """The forecast summary pseudo-state (ADR 0015), None on any failure.

        One ``weather.get_forecasts`` call per cycle, never fatal: without it
        the forecast States are simply absent this cycle.
        """
        weather = next((s for s in states if s.entity_id == WEATHER_ENTITY), None)
        if weather is None or weather.state in ("unavailable", "unknown"):
            return None
        try:
            entries = await self._client.get_weather_forecast(WEATHER_ENTITY)
        except Exception as exc:  # noqa: BLE001 - the forecast never fails a cycle
            logger.warning("Forecast unusable this cycle: %s", exc)
            return None
        summary = summarize(
            entries,
            cycle_at,
            gel_h=self._meteo.gel_horizon_h,
            pluie_h=self._meteo.pluie_horizon_h,
            vent_h=self._meteo.vent_horizon_h,
        )
        if summary is None:
            logger.warning("Forecast has no usable entry this cycle")
            return None
        # Last rain actually observed (ADR 0014): this cycle's weather state or
        # the latest rainy snapshot of the lookback window; readers apply
        # ``meteo.pluie_observee_h`` against their own clock.
        if weather.state in RAIN_STATES:
            last_rain: str | None = cycle_at.isoformat()
        else:
            last_rain = self._store.last_rain_since(
                cycle_at - timedelta(days=RAIN_LOOKBACK_DAYS)
            )
        summary["pluie_observee_le"] = last_rain
        return HaState(entity_id=FORECAST_ENTITY, state="ok", attributes=summary)

    async def _record_light(self, cycle_at: datetime, states: list[HaState]) -> None:
        by_id = {state.entity_id: state for state in states}
        sun = by_id.get(SUN_ENTITY)
        soleil = sun.state if sun is not None else None
        analysis = await self._analyze_image(by_id.get(IMAGE_SOURCE))
        lumiere = classify(analysis, soleil)
        try:
            self._store.create_light_reading(
                cycle_at,
                lumiere,
                soleil,
                analysis.luminance if analysis else None,
                analysis.saturation if analysis else None,
            )
        except Exception:  # noqa: BLE001 - the light reading never fails a cycle
            logger.exception("Relevé lumière persistence failed this cycle.")
            return
        logger.info("Relevé lumière: %s at %s", lumiere, cycle_at.isoformat())

    async def _analyze_image(self, camera: HaState | None) -> FrameAnalysis | None:
        if camera is None or camera.state in ("unavailable", "unknown"):
            logger.warning(
                "Image source %s not usable this cycle (%s)",
                IMAGE_SOURCE,
                "missing" if camera is None else camera.state,
            )
            return None
        try:
            frame = await self._client.get_camera_frame(IMAGE_SOURCE)
            return analyze_frame(frame)
        except (HaClientError, FrameError) as exc:
            logger.warning("Image source frame unusable this cycle: %s", exc)
            return None

    async def _run_cycle_guarded(self) -> None:
        try:
            await self.run_cycle()
        except Exception as exc:  # noqa: BLE001 - continuity over perfection
            logger.exception("Unexpected error in polling cycle; continuing.")
            self._runtime.record_cycle(CycleState.ERROR)
            incidents.enregistrer(
                self._store,
                incidents.CYCLE_HA,
                f"Erreur inattendue du cycle : {type(exc).__name__}",
                now=self._clock(),
            )

    async def _fetch_states(self, cycle_at: datetime) -> list[HaState] | None:
        attempts = 1 + len(self._backoff_seconds)
        for attempt in range(1, attempts + 1):
            try:
                return await self._client.get_all_states()
            except HaConfigError:
                logger.error(
                    "HA rejected our token (401/403): configuration error, "
                    "not retrying this cycle."
                )
                incidents.enregistrer(
                    self._store,
                    incidents.CYCLE_HA,
                    "HA a refusé le token (401/403) : erreur de configuration.",
                    now=cycle_at,
                )
                return None
            except HaClientError as exc:
                logger.warning(
                    "HA unavailable (attempt %d/%d): %s", attempt, attempts, exc
                )
                if attempt < attempts:
                    await self._sleep(self._backoff_seconds[attempt - 1])
        logger.error("HA still unavailable after %d attempts; cycle failed.", attempts)
        incidents.enregistrer(
            self._store,
            incidents.CYCLE_HA,
            f"HA indisponible après {attempts} tentatives : cycle échoué.",
            now=cycle_at,
        )
        return None

    def _maybe_purge(self, cycle_at: datetime) -> None:
        if (
            self._last_purge_at is not None
            and cycle_at - self._last_purge_at < PURGE_INTERVAL
        ):
            return
        cutoff = cycle_at - timedelta(days=self._retention_days)
        removed = self._store.purge_before(cutoff)
        self._last_purge_at = cycle_at
        if removed:
            logger.info(
                "Retention purge removed %d snapshots older than %s",
                removed,
                cutoff.isoformat(),
            )
