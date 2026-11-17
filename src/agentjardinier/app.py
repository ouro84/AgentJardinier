"""FastAPI surfaces: /health (open) and /states (bearer, issue #4 arbitrage 5).

- ``/health`` never exposes any secret value; it is probed by the compose
  healthcheck.
- ``/states`` is the verdict surface: bearer-protected, 503 with an explicit
  detail until the polling loop (#5) has stored snapshots. Its full behavior
  (reading snapshots + computing states) ships with #6.
"""

import hmac
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import SecretStr

from agentjardinier import __version__
from agentjardinier.settings import Settings


class CycleState(StrEnum):
    """Outcome of the last polling cycle (wired by #5)."""

    NEVER = "never"
    OK = "ok"
    ERROR = "error"


class RuntimeStatus:
    """In-memory status shared by the app and the background loop.

    ``database`` is wired by #7 (SQLite reachable), ``thresholds`` by #6
    (thresholds file loaded). ``unknown`` until then.
    """

    def __init__(self) -> None:
        self.last_cycle_state: CycleState = CycleState.NEVER
        self.last_cycle_at: datetime | None = None
        self.database: str = "unknown"
        self.thresholds: str = "unknown"

    def record_cycle(self, state: CycleState, at: datetime | None = None) -> None:
        self.last_cycle_state = state
        self.last_cycle_at = at or datetime.now(UTC)


def bearer_guard(api_bearer_token: SecretStr) -> Callable[..., Awaitable[None]]:
    """Build the bearer dependency; constant-time compare, 401, no echoes."""

    async def dependency(
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        prefix = "Bearer "
        provided = (
            authorization[len(prefix):]
            if authorization and authorization.startswith(prefix)
            else ""
        )
        expected = api_bearer_token.get_secret_value()
        if not provided or not hmac.compare_digest(
            provided.encode(), expected.encode()
        ):
            raise HTTPException(status_code=401, detail="Unauthorized")

    return dependency


def create_app(
    settings: Settings, runtime: RuntimeStatus | None = None
) -> FastAPI:
    runtime = runtime or RuntimeStatus()
    guard = bearer_guard(settings.api_bearer_token)

    app = FastAPI(title="AgentJardinier", version=__version__)
    app.state.settings = settings
    app.state.runtime = runtime

    @app.get("/health")
    def health() -> dict[str, object]:
        # Open surface, no secret value here (probed by the compose healthcheck).
        return {
            "status": "ok",
            "version": __version__,
            "last_cycle": {
                "state": runtime.last_cycle_state.value,
                "at": (
                    runtime.last_cycle_at.isoformat() if runtime.last_cycle_at else None
                ),
            },
            "database": runtime.database,
            "thresholds": runtime.thresholds,
        }

    @app.get("/states", dependencies=[Depends(guard)])
    def states() -> dict[str, object]:
        # Locked contract (issue #4, arbitrage 5): explicit 503 until the
        # polling loop has stored snapshots; full behavior ships with #6.
        raise HTTPException(
            status_code=503,
            detail="No snapshot available yet: the polling loop has not stored any snapshot.",
        )

    return app
