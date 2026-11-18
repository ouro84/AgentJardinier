"""FastAPI surfaces: /health (open) and /states (bearer, issue #4 arbitrage 5).

- ``/health`` never exposes any secret value; it is probed by the compose
  healthcheck.
- ``/states`` is the verdict surface (full behavior since #6): reads the
  latest snapshot per entity from the store (#7) and computes each room's
  states at read time with the current thresholds (#6, arbitrage 4). 503
  with an explicit detail until the polling loop has stored snapshots.
- The polling loop (#5) runs as a background task started by the app lifespan;
  cancellation on shutdown.
"""

import asyncio
import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, SecretStr, field_validator

from agentjardinier import __version__
from agentjardinier.inventory import Inventory
from agentjardinier.polling import PollingLoop
from agentjardinier.rules import (
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import Settings
from agentjardinier.sources import SOURCES
from agentjardinier.thresholds import Thresholds

_NO_SNAPSHOT_DETAIL = (
    "No snapshot available yet: the polling loop has not stored any snapshot."
)


class DeclarationInput(BaseModel):
    """Payload of ``POST /declarations`` (issue #8, arbitrage 3).

    ``type`` is free in schema: the five product types (arrosage, rempotage,
    taille, bouturage, engrais) are documentation, not a constraint (PRD F3).
    ``date`` is optional and defaults to now - the "I just did it, standing
    next to the plant" gesture.
    """

    plante: str
    type: str
    date: str | None = None
    note: str | None = None

    @field_validator("plante", "type")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must be a non-empty string")
        return stripped

    @field_validator("date")
    @classmethod
    def _iso_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("date must be an ISO8601 timestamp") from exc
        return value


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
    snapshot_store: Any | None = None,
    thresholds: Thresholds | None = None,
    inventory: Inventory | None = None,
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
    app.state.snapshot_store = snapshot_store
    app.state.thresholds = thresholds
    app.state.inventory = inventory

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
            # Loaded inventory indicator (issue #9); reflects what this app
            # actually holds, falling back to the runtime's boot value.
            "inventory": (
                "loaded" if app.state.inventory is not None else runtime.inventory
            ),
        }

    @app.get("/states", dependencies=[Depends(guard)])
    def states() -> dict[str, object]:
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        if store is None or thresholds is None:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL)
        latest = store.latest_per_entity()
        if not latest:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL)

        rooms = []
        for source in SOURCES:
            if source.kind != "climate":
                continue
            rooms.append(
                _room_payload(source.entity_id, source.label, latest, thresholds)
            )
        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "rooms": rooms,
            "weather": _weather_payload(latest),
        }

    @app.post(
        "/declarations",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Voie d'entrée des Déclarations (glossaire). Types fermés au produit : "
            "arrosage, rempotage, taille, bouturage, engrais - le champ `type` "
            "reste libre en schéma (PRD F3). Pas de suppression : l'historique "
            "est une vérité."
        ),
    )
    def create_declaration(payload: DeclarationInput) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(
                status_code=503, detail="No persistence available yet."
            )
        # Canonical resolution (issue #9): an exact case-insensitive match on
        # the inventory 'nom' canonicalizes the label; anything else is stored
        # as declared - the label stays a free-form truth (PRD F3, no FK).
        inventory: Inventory | None = app.state.inventory
        declared = (
            inventory.resolve_nom(payload.plante)
            if inventory is not None
            else payload.plante
        )
        declared_at = payload.date or datetime.now(UTC).isoformat()
        declaration_id = store.create_declaration(
            plante=declared,
            type_=payload.type,
            date_declaree=declared_at,
            note=payload.note,
        )
        return {
            "id": declaration_id,
            "plante": declared,
            "type": payload.type,
            "date_declaree": declared_at,
            "note": payload.note,
        }

    return app


def _room_payload(
    entity_id: str,
    label: str,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
) -> dict[str, object]:
    """One room: latest snapshot measures + states computed at read time."""
    row = latest.get(entity_id)
    if row is None:
        return {
            "entity_id": entity_id,
            "label": label,
            "last_snapshot": None,
            "measured": False,
            "measures": {"temperature": None, "humidity": None},
            "states": {"ids": [], "labels": []},
        }
    horodatage, raw_state, attributes = row
    temperature, humidity = measures_from_attributes(raw_state, attributes)
    room_states = compute_room_states(
        entity_id, label, horodatage, temperature, humidity, thresholds.for_entity(entity_id)
    )
    ids = sorted(room_states.states)
    return {
        "entity_id": entity_id,
        "label": label,
        "last_snapshot": horodatage,
        "measured": room_states.measured,
        "measures": {"temperature": temperature, "humidity": humidity},
        "states": {"ids": ids, "labels": [STATE_LABELS[state_id] for state_id in ids]},
    }


def _weather_payload(
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> dict[str, object] | None:
    """Weather context: raw measures only, no weather states in M1 (arbitrage 2)."""
    for source in SOURCES:
        if source.kind != "weather":
            continue
        row = latest.get(source.entity_id)
        if row is None:
            return {
                "entity_id": source.entity_id,
                "label": source.label,
                "last_snapshot": None,
                "measures": None,
                "states": None,
            }
        horodatage, raw_state, attributes = row
        return {
            "entity_id": source.entity_id,
            "label": source.label,
            "last_snapshot": horodatage,
            "measures": {
                "temperature": _number_or_none(attributes.get("temperature")),
                "humidity": _number_or_none(attributes.get("humidity")),
                "cloud_coverage": _number_or_none(attributes.get("cloud_coverage")),
                "uv_index": _number_or_none(attributes.get("uv_index")),
            },
            "states": None,
        }
    return None


def _number_or_none(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)
