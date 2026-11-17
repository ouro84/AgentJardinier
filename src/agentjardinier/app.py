"""FastAPI surfaces: /health (open) and /states (bearer, issue #4 arbitrage 5).

- ``/health`` never exposes any secret value; it is probed by the compose
  healthcheck.
- ``/states`` is the verdict surface: bearer-protected, 503 with an explicit
  detail until the polling loop (#5) has stored snapshots. Its full behavior
  (reading snapshots + computing states) ships with #6.
- The polling loop (#5) runs as a background task started by the app lifespan;
  cancellation on shutdown.
"""

import asyncio
import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import SecretStr

from agentjardinier import __version__
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import Settings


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
    settings: Settings,
    runtime: RuntimeStatus | None = None,
    polling_loop: PollingLoop | None = None,
) -> FastAPI:
    runtime = runtime or RuntimeStatus()
    guard = bearer_guard(settings.api_bearer_token)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        task = None
        if app.state.polling_loop is not None:
            task = asyncio.create_task(
                app.state.polling_loop.run_forever(app.state.poll_interval_seconds)
            )
        yield
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="AgentJardinier", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.runtime = runtime
    app.state.polling_loop = polling_loop
    app.state.poll_interval_seconds = settings.poll_interval_minutes * 60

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
