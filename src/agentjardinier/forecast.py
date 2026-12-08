"""Summary of the hourly weather forecast (ADR 0015).

The raw ``weather.get_forecasts`` response never leaves this module: only the
values the outdoor States need are kept (ADR 0015, "Seules les valeurs utiles
entrent dans les snapshots"):

- the minimum temperature over the horizon (48 h) and when it falls;
- the maximum wind over the next 24 h (km/h, the unit the entity reports);
- the rain accumulated over the next 24 h (mm);
- the first storm or hail condition in the next 24 h.

Pure functions, no I/O: thresholds are applied at read time by the States,
never here, so a threshold change needs no new snapshot.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

HORIZON_HOURS = 48
SHORT_HORIZON_HOURS = 24
# Weather ``condition`` values for a storm or hail (HA weather integration).
STORM_CONDITIONS = frozenset({"hail", "lightning", "lightning-rainy"})
# Weather ``state`` values that count as rain actually falling (observed).
RAIN_STATES = frozenset({"rainy", "pouring", "lightning-rainy", "snowy-rainy"})
# How far back the polling looks for the last observed rain; readers apply
# ``meteo.pluie_observee_h`` (at most this) against their own clock.
RAIN_LOOKBACK_DAYS = 7


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _start(entry: dict[str, Any]) -> datetime | None:
    raw = entry.get("datetime")
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def summarize(
    entries: list[dict[str, Any]],
    now: datetime,
    *,
    gel_h: int = HORIZON_HOURS,
    pluie_h: int = SHORT_HORIZON_HOURS,
    vent_h: int = SHORT_HORIZON_HOURS,
) -> dict[str, Any] | None:
    """The forecast summary kept in the snapshots, or None without usable entries.

    An entry covers the hour starting at its ``datetime``: the one that began
    up to an hour ago still counts (it is the current hour). A field missing
    or non-numeric in an entry is skipped, never guessed. The horizons come
    from ``thresholds.yaml`` (``meteo``): frost over ``gel_h``, rain over
    ``pluie_h``, wind and storm over ``vent_h``.
    """
    horizon = now + timedelta(hours=max(gel_h, pluie_h, vent_h))
    window: list[tuple[datetime, dict[str, Any]]] = []
    for entry in entries:
        start = _start(entry)
        if start is not None and now - timedelta(hours=1) < start < horizon:
            window.append((start, entry))
    if not window:
        return None
    window.sort(key=lambda item: item[0])

    minimum: tuple[float, datetime] | None = None
    wind_max: tuple[float, datetime] | None = None
    rain = 0.0
    storm: tuple[str, datetime] | None = None
    for start, entry in window:
        temperature = _number(entry.get("temperature"))
        if (
            start < now + timedelta(hours=gel_h)
            and temperature is not None
            and (minimum is None or temperature < minimum[0])
        ):
            minimum = (temperature, start)
        if start < now + timedelta(hours=vent_h):
            wind = _number(entry.get("wind_speed"))
            if wind is not None and (wind_max is None or wind > wind_max[0]):
                wind_max = (wind, start)
            condition = entry.get("condition")
            if storm is None and condition in STORM_CONDITIONS:
                storm = (condition, start)
        if start < now + timedelta(hours=pluie_h):
            precipitation = _number(entry.get("precipitation"))
            if precipitation is not None and precipitation > 0:
                rain += precipitation

    return {
        "horizon_h": len(window),
        "temperature_min": None if minimum is None else minimum[0],
        "temperature_min_datetime": None if minimum is None else minimum[1].isoformat(),
        "vent_max_kmh_24h": None if wind_max is None else wind_max[0],
        "vent_max_datetime": None if wind_max is None else wind_max[1].isoformat(),
        "pluie_mm_24h": round(rain, 1),
        "orage_grele_24h": None if storm is None else storm[0],
        "orage_grele_datetime": None if storm is None else storm[1].isoformat(),
    }
