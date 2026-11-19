"""Runtime status shared by the app surfaces and the background loop."""

from datetime import UTC, datetime
from enum import StrEnum


class CycleState(StrEnum):
    """Outcome of the last polling cycle (wired by #5)."""

    NEVER = "never"
    OK = "ok"
    ERROR = "error"


class RuntimeStatus:
    """In-memory status shared by the app and the polling loop.

    ``database`` is wired by #7 (SQLite reachable), ``thresholds`` by #6
    (thresholds file loaded), ``inventory`` by #9 (inventory file loaded).
    ``unknown`` until then.
    """

    def __init__(self) -> None:
        self.last_cycle_state: CycleState = CycleState.NEVER
        self.last_cycle_at: datetime | None = None
        self.database: str = "unknown"
        self.thresholds: str = "unknown"
        self.inventory: str = "unknown"
        self.calendar: str = "unknown"

    def record_cycle(self, state: CycleState, at: datetime | None = None) -> None:
        self.last_cycle_state = state
        self.last_cycle_at = at or datetime.now(UTC)
