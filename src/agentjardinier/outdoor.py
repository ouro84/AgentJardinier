"""Forecast States of an outdoor plant (ADR 0014, ADR 0015).

Three States, computed at read time from the forecast summary the polling
stores (``previsions.meteo``) - never stored, like every State:

- ``gel_prevu``: the minimum forecast over ``gel_horizon_h`` (plus the plant's
  Zone offset) is below the plant's cold threshold (its species ``froid``, else
  the weather ``gel``);
- ``vent_fort``: forecast wind above ``vent_fort_kmh`` over ``vent_horizon_h``;
- ``orage_grele``: a storm or hail condition over ``vent_horizon_h``.

The last two only concern plants marked ``fragile_vent``. They are kept out of
``rules.STATE_LABELS`` on purpose: that dict is the 4-state climate contract.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from agentjardinier.inventory import Inventory, Plant
from agentjardinier.rooms import is_outdoor, zone_by_id
from agentjardinier.sources import FORECAST_ENTITY, WEATHER_ENTITY
from agentjardinier.thresholds import Thresholds

GEL_PREVU = "gel_prevu"
VENT_FORT = "vent_fort"
ORAGE_GRELE = "orage_grele"

PREVISION_LABELS: dict[str, str] = {
    GEL_PREVU: "gel prévu",
    VENT_FORT: "vent fort prévu",
    ORAGE_GRELE: "orage ou grêle prévu",
}

LatestRow = tuple[str, str, dict[str, Any]]
# A forecast summary older than the weather reading by more than this is stale
# (the forecast call has been failing): ignored rather than trusted.
_STALE = 3 * 3600


@dataclass(frozen=True)
class PrevisionEtat:
    """One active forecast State with the figures behind it."""

    state_id: str
    valeur: float | str  # minimum (deg C), wind (km/h) or the storm condition
    seuil: float | None  # the threshold crossed (None for a storm)
    quand: str | None  # ISO datetime of the forecast hour


def _seconds(horodatage: str) -> float | None:
    try:
        return datetime.fromisoformat(horodatage.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _summary(latest: dict[str, LatestRow]) -> dict[str, Any] | None:
    row = latest.get(FORECAST_ENTITY)
    if row is None or row[1] != "ok":
        return None
    weather = latest.get(WEATHER_ENTITY)
    if weather is not None:
        forecast_at, weather_at = _seconds(row[0]), _seconds(weather[0])
        if forecast_at is not None and weather_at is not None:
            if weather_at - forecast_at > _STALE:
                return None
    return row[2]


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def forecast_states(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, LatestRow],
    thresholds: Thresholds,
) -> tuple[PrevisionEtat, ...]:
    """The plant's active forecast States; empty indoors or without a forecast."""
    if not is_outdoor(plant.piece):
        return ()
    summary = _summary(latest)
    if summary is None:
        return ()
    states: list[PrevisionEtat] = []
    found = zone_by_id(plant.zone)
    offset = found[1].decalage_degc if found is not None else 0.0
    froid = inventory.resolved_thresholds(plant, thresholds).froid
    minimum = _number(summary.get("temperature_min"))
    if minimum is not None and minimum + offset < froid:
        states.append(
            PrevisionEtat(
                GEL_PREVU,
                round(minimum + offset, 1),
                froid,
                summary.get("temperature_min_datetime"),
            )
        )
    if plant.fragile_vent:
        wind = _number(summary.get("vent_max_kmh_24h"))
        if wind is not None and wind > thresholds.meteo.vent_fort_kmh:
            states.append(
                PrevisionEtat(
                    VENT_FORT,
                    wind,
                    thresholds.meteo.vent_fort_kmh,
                    summary.get("vent_max_datetime"),
                )
            )
        storm = summary.get("orage_grele_24h")
        if isinstance(storm, str):
            states.append(
                PrevisionEtat(ORAGE_GRELE, storm, None, summary.get("orage_grele_datetime"))
            )
    return tuple(states)


def prevision_ids(states: tuple[PrevisionEtat, ...]) -> list[str]:
    return [state.state_id for state in states]


def prevision_labels(states: tuple[PrevisionEtat, ...]) -> list[str]:
    return [PREVISION_LABELS[state.state_id] for state in states]


@dataclass(frozen=True)
class PluieInfo:
    """Why rain postpones an outdoor plant's watering (ADR 0014)."""

    raison: str  # "prevue" or "observee"
    mm: float | None  # forecast cumul, None when observed
    quand: str | None  # ISO instant of the last observed rain


def pluie_repousse_arrosage(
    plant: Plant,
    latest: dict[str, LatestRow],
    thresholds: Thresholds,
    now: datetime,
) -> PluieInfo | None:
    """Rain that postpones the watering advice of an outdoor plant, or None.

    Never creates a Declaration. A plant in a ``sous_abri`` Zone is not rained
    on, so rain never postpones its watering. Forecast rain (at least
    ``pluie_mm`` over ``pluie_horizon_h``) wins over observed rain (a rainy
    snapshot within ``pluie_observee_h``).
    """
    if not is_outdoor(plant.piece):
        return None
    found = zone_by_id(plant.zone)
    if found is not None and found[1].abri == "sous_abri":
        return None
    summary = _summary(latest)
    if summary is None:
        return None
    mm = _number(summary.get("pluie_mm_24h"))
    if mm is not None and mm > 0 and mm >= thresholds.meteo.pluie_mm:
        return PluieInfo("prevue", mm, None)
    last = summary.get("pluie_observee_le")
    seconds = _seconds(last) if isinstance(last, str) else None
    if seconds is not None:
        age = now.timestamp() - seconds
        if 0 <= age <= thresholds.meteo.pluie_observee_h * 3600:
            return PluieInfo("observee", None, last)
    return None
