"""Snapshot store interface (defined in #5; SQLite implementation in #7).

The polling loop writes through this interface only - the SQLite store lands
behind the same calls (verdict arbitrage 6: interface in #5, storage in #7).
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from agentjardinier.ha_client import HaState


class SnapshotStore(Protocol):
    def save_cycle(self, cycle_at: datetime, states: Sequence[HaState]) -> None:
        """Persist one cycle's source states (one transaction in #7)."""
        ...

    def purge_before(self, cutoff: datetime) -> int:
        """Rolling retention (arbitrage 4): drop snapshots older than cutoff."""
        ...


class InMemorySnapshotStore:
    """In-memory implementation, used until #7 ships the SQLite store."""

    def __init__(self) -> None:
        self.cycles: list[tuple[datetime, list[HaState]]] = []
        self.purge_calls: list[datetime] = []

    def save_cycle(self, cycle_at: datetime, states: Sequence[HaState]) -> None:
        self.cycles.append((cycle_at, list(states)))

    def purge_before(self, cutoff: datetime) -> int:
        self.purge_calls.append(cutoff)
        kept = [(at, states) for at, states in self.cycles if at >= cutoff]
        removed = len(self.cycles) - len(kept)
        self.cycles = kept
        return removed
