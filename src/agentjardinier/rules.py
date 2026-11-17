"""Climate rules: pure, deterministic functions (ADR 0002, arbitrage 2).

Contract: the four state ids below are THE contract (tests, YAML keys,
future MCP); the labels are the same words with spaces for display and the
LLM. Changing a state = changing tests. No I/O, no clock: a rule maps
(measures, thresholds) to the set of active states - empty set = the room
is within its zone.

Excluded by the M1 verdicts (arbitrage 2, traced on issue #6): ``sombre``
(no light measurement - see M4/#20), weather global states (gel/canicule,
candidates for M2b alerts), seasonal windows (M2b).
"""

from dataclasses import dataclass
from typing import Any

from agentjardinier.thresholds import RoomThresholds

AIR_SEC = "air_sec"
AIR_HUMIDE = "air_humide"
FROID = "froid"
CHAUD = "chaud"

STATE_LABELS: dict[str, str] = {
    AIR_SEC: "air sec",
    AIR_HUMIDE: "air humide",
    FROID: "froid",
    CHAUD: "chaud",
}


@dataclass(frozen=True)
class RoomStates:
    """One room's computed state at one snapshot."""

    entity_id: str
    label: str
    horodatage: str | None
    temperature: float | None
    humidity: float | None
    measured: bool
    states: frozenset[str]


def measures_from_attributes(
    raw_state: str, attributes: dict[str, Any]
) -> tuple[float | None, float | None]:
    """Extract (temperature, humidity) from a HA state object, or (None, None).

    ``unavailable``/``unknown`` entities report no measure; a non-numeric
    attribute is treated as no measure rather than guessed (SPEC: never
    invent a value).
    """
    if raw_state in ("unavailable", "unknown"):
        return None, None
    return _as_number(attributes.get("current_temperature")), _as_number(
        attributes.get("current_humidity")
    )


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def compute_room_states(
    entity_id: str,
    label: str,
    horodatage: str | None,
    temperature: float | None,
    humidity: float | None,
    thresholds: RoomThresholds,
) -> RoomStates:
    """Pure mapping: measures + thresholds -> the room's active state set."""
    states: set[str] = set()
    if temperature is not None:
        if temperature < thresholds.froid:
            states.add(FROID)
        if temperature > thresholds.chaud:
            states.add(CHAUD)
    if humidity is not None:
        if humidity < thresholds.air_sec:
            states.add(AIR_SEC)
        if humidity > thresholds.air_humide:
            states.add(AIR_HUMIDE)
    return RoomStates(
        entity_id=entity_id,
        label=label,
        horodatage=horodatage,
        temperature=temperature,
        humidity=humidity,
        measured=temperature is not None or humidity is not None,
        states=frozenset(states),
    )
