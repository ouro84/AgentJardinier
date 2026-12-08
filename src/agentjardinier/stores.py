"""Snapshot store interface (defined in #5; SQLite implementation in #7).

The polling loop writes through this interface only - the SQLite store lands
behind the same calls (verdict arbitrage 6: interface in #5, storage in #7).
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol

from agentjardinier.forecast import RAIN_STATES
from agentjardinier.ha_client import HaState
from agentjardinier.sources import WEATHER_ENTITY


class SnapshotStore(Protocol):
    def save_cycle(self, cycle_at: datetime, states: Sequence[HaState]) -> None:
        """Persist one cycle's source states (one transaction in #7)."""
        ...

    def purge_before(self, cutoff: datetime) -> int:
        """Rolling retention (arbitrage 4): drop snapshots older than cutoff."""
        ...

    def last_rain_since(self, cutoff: datetime) -> str | None:
        """Latest snapshot instant at or after ``cutoff`` where the weather
        Source reported rain, else None (ADR 0014: rain postpones watering)."""
        ...

    def create_light_reading(
        self,
        horodatage: datetime,
        lumiere: str,
        soleil: str | None,
        luminance: float | None,
        saturation: float | None,
    ) -> None:
        """Persist one Relevé lumière (M4, #20); never purged."""
        ...

    def create_incident(
        self,
        *,
        type_: str,
        source: str,
        canal: str,
        detail: str,
        survenu_le: str,
        enregistre_le: str,
    ) -> int:
        """Append one Incident (ADR 0011): a failed cycle, for the loop."""
        ...


class InMemorySnapshotStore:
    """In-memory implementation, used until #7 ships the SQLite store."""

    def __init__(self) -> None:
        self.cycles: list[tuple[datetime, list[HaState]]] = []
        self.purge_calls: list[datetime] = []
        self.light_readings: list[dict[str, Any]] = []
        self.incidents: list[dict[str, Any]] = []

    def save_cycle(self, cycle_at: datetime, states: Sequence[HaState]) -> None:
        self.cycles.append((cycle_at, list(states)))

    def last_rain_since(self, cutoff: datetime) -> str | None:
        rainy = [
            at
            for at, states in self.cycles
            if at >= cutoff
            and any(
                s.entity_id == WEATHER_ENTITY and s.state in RAIN_STATES for s in states
            )
        ]
        return max(rainy).isoformat() if rainy else None

    def purge_before(self, cutoff: datetime) -> int:
        self.purge_calls.append(cutoff)
        kept = [(at, states) for at, states in self.cycles if at >= cutoff]
        removed = len(self.cycles) - len(kept)
        self.cycles = kept
        return removed

    def create_light_reading(
        self,
        horodatage: datetime,
        lumiere: str,
        soleil: str | None,
        luminance: float | None,
        saturation: float | None,
    ) -> None:
        self.light_readings.append(
            {
                "horodatage": horodatage,
                "lumiere": lumiere,
                "soleil": soleil,
                "luminance": luminance,
                "saturation": saturation,
            }
        )

    def create_incident(
        self,
        *,
        type_: str,
        source: str,
        canal: str,
        detail: str,
        survenu_le: str,
        enregistre_le: str,
    ) -> int:
        self.incidents.append(
            {
                "type": type_,
                "source": source,
                "canal": canal,
                "detail": detail,
                "survenu_le": survenu_le,
                "enregistre_le": enregistre_le,
            }
        )
        return len(self.incidents)
