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
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, SecretStr, field_validator

from agentjardinier import __version__
from agentjardinier.advice import (
    AdviceNoSnapshots,
    AdviceUnknownPlant,
    generate_advice,
)
from agentjardinier.calendar import Calendar
from agentjardinier.inventory import Inventory
from agentjardinier.llm import LlmError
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
    calendar: Calendar | None = None,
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
        # The MCP transport (#12) needs its session manager running for the
        # lifetime of the app; mounted surfaces keep their own lifecycles.
        session_manager = getattr(app.state, "mcp_session_manager", None)
        async with AsyncExitStack() as stack:
            if session_manager is not None:
                await stack.enter_async_context(session_manager.run())
            try:
                yield
            finally:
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
    app.state.calendar = calendar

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
            # Loaded calendar indicator (issue #26), same convention.
            "calendar": (
                "loaded" if app.state.calendar is not None else runtime.calendar
            ),
        }

    @app.get("/states", dependencies=[Depends(guard)])
    def states() -> dict[str, object]:
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        if store is None or thresholds is None:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL)
        payload = states_payload(store, thresholds)
        if payload is None:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL)
        return payload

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
        try:
            return register_declaration(
                store,
                app.state.inventory,
                payload.plante,
                payload.type,
                payload.date,
                payload.note,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=503, detail="No persistence available yet."
            ) from exc

    @app.get(
        "/advice",
        dependencies=[Depends(guard)],
        description=(
            "Le Conseil (glossaire) : États par plante + Inventaire + dernière"
            " Déclaration par type + météo + date, formulés par le LLM (ADR"
            " 0002, borné à la formulation). Paramètre plante optionnel"
            " (nom/id d'Inventaire). Chaque Conseil généré est stocké"
            " (advice_log), jamais supprimé."
        ),
    )
    def advice(plante: str | None = None) -> dict[str, object]:
        store = app.state.snapshot_store
        inventory: Inventory | None = app.state.inventory
        thresholds = app.state.thresholds
        if store is None or thresholds is None or inventory is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Advice surface unavailable until inventory, thresholds"
                    " and store are loaded."
                ),
            )
        try:
            return generate_advice(
                settings=app.state.settings,
                inventory=inventory,
                store=store,
                thresholds=thresholds,
                plant_id=plante,
            )
        except AdviceUnknownPlant as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AdviceNoSnapshots as exc:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL) from exc
        except LlmError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    # The MCP surface (#12): five tools over the same stores/rules, mounted
    # LAST at "/" so FastAPI routes match first and the exact POST /mcp
    # lands on the transport with no redirect. Function-local import (this
    # module defines the payload helpers it reuses - no import cycle).
    from agentjardinier.mcp_server import mount_mcp

    mount_mcp(app)

    return app


def states_payload(store: Any, thresholds: Thresholds) -> dict[str, object] | None:
    """The /states body (issue #4 arbitrage 5), shared by HTTP and MCP (#12).

    ``None`` means no snapshot exists yet: the polling loop has not run.
    """
    latest = store.latest_per_entity()
    if not latest:
        return None
    rooms = []
    for source in SOURCES:
        if source.kind != "climate":
            continue
        rooms.append(_room_payload(source.entity_id, source.label, latest, thresholds))
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "rooms": rooms,
        "weather": _weather_payload(latest),
    }


def register_declaration(
    store: Any,
    inventory: Inventory | None,
    plante: str,
    declaration_type: str,
    date: str | None = None,
    note: str | None = None,
) -> dict[str, object]:
    """Validate, canonicalize and persist one Declaration (issue #8, #9).

    Shared by ``POST /declarations`` and the MCP tool ``declare_care``: one
    store, one canonicalization policy, no duplication.
    """
    if store is None:
        raise ValueError("No persistence available yet.")
    payload = DeclarationInput(plante=plante, type=declaration_type, date=date, note=note)
    inventory_resolved = (
        inventory.resolve_nom(payload.plante)
        if inventory is not None
        else payload.plante
    )
    declared_at = payload.date or datetime.now(UTC).isoformat()
    declaration_id = store.create_declaration(
        plante=inventory_resolved,
        type_=payload.type,
        date_declaree=declared_at,
        note=payload.note,
    )
    return {
        "id": declaration_id,
        "plante": inventory_resolved,
        "type": payload.type,
        "date_declaree": declared_at,
        "note": payload.note,
    }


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
