"""FastAPI surfaces: /health (open) and /states (bearer, issue #4 arbitrage 5).

- ``/health`` never exposes any secret value; it is probed by the compose
  healthcheck.
- ``/states`` is the verdict surface (full behavior since #6): reads the
  latest snapshot per entity from the store (#7) and computes each room's
  states at read time with the current thresholds (#6, arbitrage 4). 503
  with an explicit detail until the polling loop has stored snapshots.
- The polling loop (#5) runs as a background task started by the app lifespan;
  cancellation on shutdown.
- The UI static export (M3, ADR 0003): when ``STATIC_DIR`` points at the
  Next.js export, a GET catch-all serves its files (page.html per fixed
  route, exact paths for assets). Declared BEFORE the MCP mount and
  GET-only, so explicit API routes match first and ``POST /mcp`` still
  lands on the transport.
"""

import asyncio
import base64
import binascii
import hmac
import re
import unicodedata
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, SecretStr, field_validator

from agentjardinier import __version__, appels_llm, avis, hermes_wake, incidents
from agentjardinier.advice import (
    AdviceNoSnapshots,
    AdviceUnknownPlant,
    generate_advice,
)
from agentjardinier.alerts import (
    alerts_payload,
    meteo_payload,
    open_note,
    open_windows,
)
from agentjardinier.calendar import Calendar
from agentjardinier.care import care_schedule, due_care
from agentjardinier.images import RechercheIndisponible, rechercher_especes, resolve_images
from agentjardinier.inventory import (
    Inventory,
    Plant,
    inventory_from_yaml,
    overrides_only,
    plant_from_raw,
)
from agentjardinier.evaluation import evaluation_payload
from agentjardinier.facteurs import is_candidate
from agentjardinier.journal import (
    JournalError,
    JournalNotFound,
    confirmer_cas,
    noter,
    reference,
)
from agentjardinier.inventory_writer import serialize, write_inventory
from agentjardinier.movement import MOVEMENT_TYPES, MovementError, apply_movement
from agentjardinier.placement import PlacementError, place, unplace
from agentjardinier.light import light_overview
from agentjardinier.llm import LlmError, analyze_photo
from agentjardinier.outdoor import (
    PREVISION_LABELS,
    forecast_states,
    pluie_repousse_arrosage,
    prevision_ids,
    prevision_labels,
)
from agentjardinier.polling import PollingLoop
from agentjardinier.illustrations import STYLES, IllustrationService, cle_espece
from agentjardinier.plan_edit import PlanEditError, PlanNotFound, add_shape, delete_shape, update_shape
from agentjardinier.plans import EMPTY as EMPTY_PLANS
from agentjardinier.plans_writer import write_plans
from agentjardinier.plans import PlanRegistry, plans_payload
from agentjardinier.rooms import (
    estimated_rooms,
    is_estimated,
    is_outdoor,
    latest_with_estimates,
    outdoor_rooms,
    plant_row,
    room_label,
)
from agentjardinier.rules import (
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import Settings
from agentjardinier.sources import SOURCES
from agentjardinier.species import AUTEUR_ARNAUD, SpeciesError, rattacher
from agentjardinier.thresholds import Thresholds

_NO_SNAPSHOT_DETAIL = (
    "No snapshot available yet: the polling loop has not stored any snapshot."
)

_DECLARATION_TYPES = ("arrosage", "rempotage", "taille", "bouturage", "engrais")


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
    # Arrival of a ``rentree`` (indoor room id) or a ``sortie`` (Zone id), ADR 0014.
    piece: str | None = None

    @field_validator("plante", "type")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must be a non-empty string")
        return stripped

    @field_validator("piece")
    @classmethod
    def _blank_piece_is_absent(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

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


class PositionInput(BaseModel):
    """Where a plant is dropped on a plan (ADR 0017): percent of its size."""

    plan: Literal["interieur", "exterieur"]
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)


class ShapeCreate(BaseModel):
    """A shape drawn on a plan (ADR 0017); a piece or a zone creates its room."""

    type: Literal["piece", "zone", "decor"]
    label: str = Field(min_length=1, max_length=60)
    points: list[tuple[float, float]] = Field(min_length=3, max_length=64)
    piece: str | None = None  # a zone's outdoor room (optional when there is only one)
    exposition: str | None = Field(default=None, max_length=120)
    abri: Literal["decouvert", "abrite", "sous_abri"] = "decouvert"


class ShapeUpdate(BaseModel):
    points: list[tuple[float, float]] | None = Field(default=None, min_length=3, max_length=64)
    label: str | None = Field(default=None, min_length=1, max_length=60)
    masque: bool | None = None
    exposition: str | None = Field(default=None, max_length=120)
    abri: Literal["decouvert", "abrite", "sous_abri"] | None = None


class PlantInput(BaseModel):
    """Payload of the inventory write endpoints (M3, F13, grilling Q1).

    The five care types live in the UI as closed buttons, but ``type``-like
    freedom is not needed here: the inventory contract itself (field set,
    slug ids, threshold relations) is enforced by ``plant_from_raw``, the
    exact validation the YAML load uses - one contract, one implementation.
    """

    nom: str
    espece: str
    piece: str
    # Overrides of the Fiche espèce (ADR 0008): absent or empty = the fiche.
    exigences: dict[str, float] = {}
    lumiere: str | None = None
    groupe: str | None = None
    arrosage: str | None = None
    saisonnalite: str | None = None
    pot: str | None = None
    note: str | None = None
    emplacement: str | None = None
    pot_matiere: str | None = None
    date_acquisition: str | None = None
    substrat: str | None = None
    humidite_cible: float | None = None
    # Outdoor plants (ADR 0014); validated by plant_from_raw against the room.
    zone: str | None = None
    mode: str | None = None
    hivernage: str | None = None
    piece_hiver: str | None = None
    arrosage_exterieur: str | None = None
    fragile_vent: bool = False

    @field_validator("zone", "mode", "hivernage", "piece_hiver", "arrosage_exterieur")
    @classmethod
    def _blank_outdoor_is_absent(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("nom", "espece")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must be a non-empty string")
        return stripped

    @field_validator("lumiere", "groupe", "arrosage", "saisonnalite")
    @classmethod
    def _blank_is_absent(cls, value: str | None) -> str | None:
        # An emptied field means "back to the fiche", not an error.
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class PhotoInput(BaseModel):
    """A plant photo for the prefill (issue #21 PR B): base64, never stored."""

    image: str
    mime: Literal["image/jpeg", "image/png", "image/webp"]


class AvisInput(BaseModel):
    """A question about one plant, with an optional photo (issue #110, ADR 0012)."""

    plante: str
    question: str = Field(min_length=1, max_length=1000)
    fil: str | None = Field(default=None, max_length=64)
    image: str | None = None
    mime: Literal["image/jpeg", "image/png", "image/webp"] | None = None


PHOTO_MAX_BYTES = 4 * 1024 * 1024  # the UI sends a 1024 px JPEG, far below


def _species_fiches(store: Any) -> list:
    return (
        store.species_fiches()
        if store is not None and hasattr(store, "species_fiches")
        else []
    )


def _candidat_payload(
    espece: str,
    nom_courant: str | None,
    confiance: float | None,
    fiche: Any,
    image: Any,
) -> dict[str, object]:
    """One species candidate, as the add form shows it (photo or search, #103)."""
    return {
        "espece": espece,
        "nom_courant": nom_courant,
        "confiance": confiance,
        "fiche": None if fiche is None else _fiche_payload(fiche),
        "image": None if image is None else {"url": image.url, "credit": image.credit},
    }


def _fiche_payload(fiche: Any) -> dict[str, object]:
    """A Fiche espèce as the form prefill needs it (sources included)."""
    return {
        "espece": fiche.espece,
        "nom_courant": fiche.nom_courant,
        "groupe": fiche.groupe,
        "lumiere": fiche.lumiere,
        "arrosage": fiche.arrosage,
        "saisonnalite": fiche.saisonnalite,
        "exigences": dict(fiche.exigences),
        "note": fiche.note,
        "hivernage": fiche.hivernage,
        "sources": list(fiche.urls),
        "auteur": fiche.auteur,
        "revise_le": fiche.revise_le,
    }


class SpeciesRefusInput(BaseModel):
    """Arnaud refuses the current Fiche espèce of a species (ADR 0009, Q3b)."""

    espece: str
    motif: str


class NotationInput(BaseModel):
    """One Notation from the UI (E7, ADR 0010); values checked by journal."""

    cible: str
    id: int
    note: str
    motif: str | None = None


class IncidentInput(BaseModel):
    """An Incident declared by Arnaud from the Journal (ADR 0011)."""

    detail: str
    survenu_le: str | None = None


class CasInput(BaseModel):
    """A multi-factor candidate confirmed with its reason (S4, ADR 0010)."""

    conseil_id: int
    raison: str


def _notation_view(note: dict[str, Any] | None) -> dict[str, Any] | None:
    if note is None:
        return None
    return {
        "pertinent": note["note"] == "pertinent",
        "note": note["note"],
        "motif": note["motif"],
        "canal": note["canal"],
        "rated_at": note["notee_le"],
    }


def _journal_payload(store: Any, now: datetime) -> dict[str, object]:
    """E7: rated items with their references, S4 candidates, Journal counts."""
    sollicitations = store.recent_sollicitations(limit=50)
    notes_s = store.latest_notations("sollicitation", [s["id"] for s in sollicitations])
    conseils = store.recent_asked_advice(limit=50)
    notes_c = store.latest_notations("conseil", [c["id"] for c in conseils])
    items_s = [
        {
            "id": s["id"],
            "ref": reference("sollicitation", s["id"]),
            "type": s["type"],
            "plante": s["plante"],
            "texte": s["texte"],
            "envoyee_le": s["envoyee_le"],
            "actionnable": s["actionnable"],
            "notation": _notation_view(notes_s.get(s["id"])),
        }
        for s in sollicitations
    ]
    items_c = [
        {
            "id": c["id"],
            "ref": reference("conseil", c["id"]),
            "plante": c["plante"],
            "texte": c["texte"],
            "horodatage": c["horodatage"],
            "notation": _notation_view(notes_c.get(c["id"])),
        }
        for c in conseils
    ]
    avis_recents = store.recent_avis(limit=50)
    notes_a = store.latest_notations("avis", [a["id"] for a in avis_recents])
    items_a = [
        {
            "id": a["id"],
            "ref": reference("avis", a["id"]),
            "fil": a["fil"],
            "plante": a["plante"],
            "question": a["question"],
            "texte": a["texte"],
            "statut": a["statut"],
            "certitude": a["certitude"],
            "photo_lue": a["photo_lue"],
            "cree_le": a["cree_le"],
            "notation": _notation_view(notes_a.get(a["id"])),
        }
        for a in avis_recents
    ]
    notations_avis = [i["notation"] for i in items_a if i["notation"] is not None]
    candidats_bruts = [
        a for a in store.recent_advice(limit=200) if is_candidate(a["facteurs"] or {})
    ]
    cas = store.latest_cas([a["id"] for a in candidats_bruts])
    candidats = [
        {
            "id": a["id"],
            "ref": reference("conseil", a["id"]),
            "origine": a["origine"],
            "plante": a["plante"],
            "texte": a["texte"],
            "horodatage": a["horodatage"],
            "familles": {
                nom: f["familles"]
                for nom, f in a["facteurs"].items()
                if len(f.get("familles", ())) >= 2
            },
            "cas": cas.get(a["id"]),
        }
        for a in candidats_bruts
    ]
    notations = [i["notation"] for i in items_s + items_c if i["notation"] is not None]
    pertinents = sum(1 for n in notations if n["note"] == "pertinent")
    debut_mois = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    return {
        "generated_at": now.isoformat(),
        "sollicitations": items_s,
        "conseils": items_c,
        "avis": items_a,
        "candidats": candidats,
        "incidents": store.recent_incidents(limit=30),
        "stats": {
            "notees": len(notations),
            "pertinents": pertinents,
            "dangereux": sum(1 for n in notations if n["note"] == "dangereux"),
            "part_pertinents": (pertinents / len(notations)) if notations else None,
            "a_noter": len(items_s) + len(items_c) - len(notations),
            "proactives_ce_mois": sum(1 for i in items_s if i["envoyee_le"] >= debut_mois),
        },
        # ADR 0012: the Avis are rated but stay outside S1-S4, so they have
        # their own counts and never enter ``stats``.
        "stats_avis": {
            "notees": len(notations_avis),
            "pertinents": sum(1 for n in notations_avis if n["note"] == "pertinent"),
            "dangereux": sum(1 for n in notations_avis if n["note"] == "dangereux"),
            "a_noter": len(items_a) - len(notations_avis),
        },
    }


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
    inventory_path: Path | None = None,
    illustrations: IllustrationService | None = None,
    plans: PlanRegistry | None = None,
    plans_path: Path | None = None,
    rooms_path: Path | None = None,
) -> FastAPI:
    runtime = runtime or RuntimeStatus()
    guard = bearer_guard(settings.api_bearer_token)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # ADR 0011: every start is an Incident - it explains polling holes.
        incidents.enregistrer(
            app.state.snapshot_store, incidents.DEMARRAGE, f"version {__version__}"
        )
        task = None
        if app.state.polling_loop is not None:
            task = asyncio.create_task(
                app.state.polling_loop.run_forever(app.state.poll_interval_seconds)
            )
        # The MCP transport (#12) needs its session manager running for the
        # lifetime of the app; mounted surfaces keep their own lifecycles.
        session_manager = getattr(app.state, "mcp_session_manager", None)
        if app.state.illustrations is not None:
            app.state.illustrations.start()
        async with AsyncExitStack() as stack:
            if session_manager is not None:
                await stack.enter_async_context(session_manager.run())
            try:
                yield
            finally:
                if app.state.illustrations is not None:
                    app.state.illustrations.stop()
                if task is not None:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

    app = FastAPI(title="AgentJardinier", version=__version__, lifespan=lifespan)
    if settings.ui_dev_origin:
        # Dev only (UI_DEV_ORIGIN, empty by default): one fixed origin, the
        # production UI is served same-origin by this very app (ADR 0003).
        app.add_middleware(  # type: ignore[arg-type]
            CORSMiddleware,
            allow_origins=[settings.ui_dev_origin],
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.state.settings = settings
    app.state.inventory_path = inventory_path
    app.state.runtime = runtime
    app.state.polling_loop = polling_loop
    app.state.poll_interval_seconds = settings.poll_interval_minutes * 60
    app.state.snapshot_store = snapshot_store
    app.state.thresholds = thresholds
    # ADR 0008: the effective plants read the agent's memory (Fiches espèce)
    # held by the store; the YAML keeps only the overrides.
    if inventory is not None and snapshot_store is not None and hasattr(snapshot_store, "species_fiches"):
        inventory = Inventory(inventory.raw_plants, snapshot_store.species_fiches())
    app.state.inventory = inventory
    app.state.calendar = calendar
    app.state.illustrations = illustrations
    app.state.plans = plans if plans is not None else EMPTY_PLANS
    app.state.plans_path = plans_path
    app.state.rooms_path = rooms_path
    if illustrations is not None:
        illustrations.bind(
            lambda: [p.espece for p in app.state.inventory.plants]
            if app.state.inventory is not None
            else []
        )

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

    @app.get("/plans", dependencies=[Depends(guard)])
    def get_plans() -> dict[str, object]:
        """Shapes of the house and garden plans (ADR 0017), read-only."""
        return plans_payload(app.state.plans)

    def _commit_plans(candidate: PlanRegistry) -> None:
        if app.state.plans_path is None or app.state.rooms_path is None:
            raise HTTPException(status_code=503, detail="Plans write surface unavailable.")
        try:
            fresh, _ = write_plans(app.state.plans_path, app.state.rooms_path, candidate)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        app.state.plans = fresh

    def _plan_edit(action: Callable[[], PlanRegistry]) -> None:
        try:
            _commit_plans(action())
        except PlanNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PlanEditError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post(
        "/plans/{plan_id}/formes",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Dessine une forme (ADR 0017). Une pièce crée une pièce estimée,"
            " une zone crée une Zone d'une pièce extérieure ; le décor ne crée"
            " rien. Écrit config/plans.yaml (validé avant, atomique), sans"
            " redémarrage."
        ),
    )
    def shape_create(plan_id: str, payload: ShapeCreate) -> dict[str, object]:
        before = {s.id for p in app.state.plans.plans if p.id == plan_id for s in p.shapes}
        _plan_edit(
            lambda: add_shape(
                app.state.plans,
                plan_id,
                type=payload.type,
                label=payload.label,
                points=tuple(payload.points),
                parent=payload.piece,
                exposition=payload.exposition,
                abri=payload.abri,
            )
        )
        plan = next(p for p in app.state.plans.plans if p.id == plan_id)
        created = next(s for s in plan.shapes if s.id not in before)
        return {"id": created.id, "ref": created.ref}

    @app.put(
        "/plans/{plan_id}/formes/{shape_id}",
        dependencies=[Depends(guard)],
        description=(
            "Modifie une forme : points, nom, masquée ou non (visuel seulement)."
            " Renommer une pièce ou une zone de rooms.yaml ne change que le nom"
            " sur le plan."
        ),
    )
    def shape_update(plan_id: str, shape_id: str, payload: ShapeUpdate) -> dict[str, str]:
        _plan_edit(
            lambda: update_shape(
                app.state.plans,
                plan_id,
                shape_id,
                points=None if payload.points is None else tuple(payload.points),
                label=payload.label,
                masque=payload.masque,
                exposition=payload.exposition,
                abri=payload.abri,
            )
        )
        return {"id": shape_id}

    @app.delete(
        "/plans/{plan_id}/formes/{shape_id}",
        status_code=204,
        dependencies=[Depends(guard)],
        description=(
            "Supprime une forme, et la pièce ou la zone créée avec elle. Refusé"
            " tant que des plantes y vivent."
        ),
    )
    def shape_delete(plan_id: str, shape_id: str) -> None:
        inventory = app.state.inventory
        plants = [] if inventory is None else inventory.raw_plants
        plan = next((p for p in app.state.plans.plans if p.id == plan_id), None)
        shape = None if plan is None else next((s for s in plan.shapes if s.id == shape_id), None)
        occupied = shape is not None and any(
            (p.zone == shape.ref) if shape.type == "zone" else (p.piece == shape.ref and p.zone is None)
            for p in plants
            if shape.type != "decor"
        )
        _plan_edit(lambda: delete_shape(app.state.plans, plan_id, shape_id, occupied))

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
                piece=payload.piece,
                inventory_path=app.state.inventory_path,
                on_inventory=_swap_inventory,
            )
        except MovementError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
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
        calendar = app.state.calendar
        if store is None or thresholds is None or inventory is None or calendar is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Advice surface unavailable until inventory, thresholds,"
                    " calendar and store are loaded."
                ),
            )
        try:
            return generate_advice(
                settings=app.state.settings,
                inventory=inventory,
                store=store,
                thresholds=thresholds,
                calendar=calendar,
                plant_id=plante,
            )
        except AdviceUnknownPlant as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AdviceNoSnapshots as exc:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL) from exc
        except LlmError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get(
        "/inventory",
        dependencies=[Depends(guard)],
        description=(
            "L'Inventaire fusionné (M3, E2) : plantes avec États calculés"
            " par plante (seuils résolus espèce > pièce > défaut), dernière"
            " Déclaration par type, retards (care), dernier Conseil"
            " (phylactère), mesures par pièce et consigne météo."
            " Lecture seule : un seul round-trip pour la planche."
        ),
    )
    def inventory_read() -> dict[str, object]:
        surfaces = _read_surfaces()
        if surfaces is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Inventory surface unavailable until inventory, thresholds"
                    " and store are loaded."
                ),
            )
        store, thresholds, inventory, calendar = surfaces
        latest = latest_with_estimates(store.latest_per_entity())
        if not latest:
            raise HTTPException(status_code=503, detail=_NO_SNAPSHOT_DETAIL)
        now = datetime.now(UTC)
        plants = [
            {
                **_plant_payload(plant, inventory, thresholds, store, calendar, now, latest),
                "illustration": _illustration_info(plant),
            }
            for plant in inventory.plants
        ]
        return {
            "generated_at": now.isoformat(),
            "compteurs": {
                "plantes": len(plants),
                "hors_zone": sum(1 for p in plants if p["etats"]["ids"]),
            },
            "pieces": _pieces_payload(latest, thresholds),
            "meteo": meteo_payload(inventory, thresholds, latest),
            "plants": plants,
        }

    def _read_surfaces() -> tuple[Any, Thresholds, Inventory, Calendar] | None:
        """The four loaded surfaces the UI read endpoints need, or None."""
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        inventory = app.state.inventory
        calendar = app.state.calendar
        if any(s is None for s in (store, thresholds, inventory, calendar)):
            return None
        return store, thresholds, inventory, calendar

    def _ensure_illustration(espece: str) -> None:
        if app.state.illustrations is not None:
            app.state.illustrations.ensure(espece)

    def _illustration_info(plant: Plant) -> dict[str, object]:
        """What the UI needs to show a species' image: its key and the styles on disk."""
        cle = cle_espece(plant.espece)
        service = app.state.illustrations
        styles = service.store.styles_of(cle) if service is not None and cle else []
        return {"cle": cle, "styles": styles}

    def _wake_if_ebauche(plant_id: str) -> None:
        """ADR 0009: an Ébauche (new, or its species corrected) wakes Hermes."""
        plant = app.state.inventory.get(plant_id)
        if plant is not None and plant.a_documenter:
            hermes_wake.planifier(
                app.state.settings, "ebauche", plant.espece, app.state.snapshot_store
            )

    def _swap_inventory(fresh: Inventory) -> None:
        """Live reload after a write that did not come from the plant form."""
        app.state.inventory = fresh

    def _writable_inventory() -> Inventory:
        """The live inventory + a writable path, or a 503 (M3 write path)."""
        inventory = app.state.inventory
        if inventory is None or app.state.inventory_path is None:
            raise HTTPException(
                status_code=503,
                detail="Inventory write surface unavailable: no loaded "
                "inventory or no INVENTORY_PATH wired.",
            )
        return inventory
    @app.get(
        "/inventory/plants/{plant_id}",
        dependencies=[Depends(guard)],
        description=(
            "La fiche plante (M3, E3) : identité, exigences résolues avec"
            " la source de chaque clé (plante / pièce / défaut), et"
            " historique fusionné Déclarations + Conseils,"
            " antichronologique, paginé (limit, offset)."
        ),
    )
    def plant_read(
        plant_id: str, limit: int = 30, offset: int = 0
    ) -> dict[str, object]:
        surfaces = _read_surfaces()
        if surfaces is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Inventory surface unavailable until inventory, thresholds"
                    " and store are loaded."
                ),
            )
        store, thresholds, inventory, calendar = surfaces
        plant = inventory.get(plant_id)
        if plant is None:
            raise HTTPException(status_code=404, detail="Unknown plant")
        latest = latest_with_estimates(store.latest_per_entity())
        historique = _historique_fusionnee(plant, store)
        total = store.count_declarations_for(plant.nom) + store.count_advice_for(
            plant.nom
        )
        return {
            "plante": {
                **_plant_payload(
                    plant,
                    inventory,
                    thresholds,
                    store,
                    calendar,
                    datetime.now(UTC),
                    latest,
                ),
                "illustration": _illustration_info(plant),
            },
            "historique": historique[max(offset, 0) : max(offset, 0) + max(limit, 0)],
            "total": total,
        }

    @app.post(
        "/inventory/plants",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Ajoute une plante à l'Inventaire (M3, E4, F13) : validation"
            " complète AVANT écriture, écriture atomique du YAML monté en"
            " volume, rechargement immédiat en mémoire (grilling Q1,"
            " 2026-11-20). La version git reste canonique (ADR 0007)."
        ),
    )
    def plant_create(payload: PlantInput) -> dict[str, str]:
        inventory = _writable_inventory()
        plants = list(inventory.raw_plants)
        plant = _plant_from_input(payload, plants, plant_id=None, fiches=inventory.fiches)
        write_inventory(app.state.inventory_path, [*plants, plant])
        app.state.inventory = inventory.with_plants([*plants, plant])
        _wake_if_ebauche(plant.id)
        _ensure_illustration(plant.espece)
        return {"id": plant.id, "nom": plant.nom}

    @app.put(
        "/inventory/plants/{plant_id}",
        dependencies=[Depends(guard)],
        description=(
            "Édite une plante de l'Inventaire (M3, E4) : même contrat que"
            " la création - validation avant écriture, écriture atomique,"
            " rechargement immédiat. L'id est stable ; le nom doit rester"
            " unique (clé canonique des Déclarations)."
        ),
    )
    def plant_update(plant_id: str, payload: PlantInput) -> dict[str, str]:
        inventory = _writable_inventory()
        plant = inventory.get(plant_id)
        if plant is None:
            raise HTTPException(status_code=404, detail="Unknown plant")
        plants = list(inventory.raw_plants)
        updated = _plant_from_input(payload, plants, plant_id=plant_id, fiches=inventory.fiches)
        before = next(p for p in plants if p.id == plant_id)
        if (before.piece, before.zone) == (updated.piece, updated.zone):
            # The form does not carry the position: keep it while the plant
            # stays in the same place (ADR 0017).
            updated = replace(updated, position=before.position)
        replaced = [updated if p.id == plant_id else p for p in plants]
        write_inventory(app.state.inventory_path, replaced)
        app.state.inventory = inventory.with_plants(replaced)
        _wake_if_ebauche(plant_id)
        _ensure_illustration(updated.espece)
        return {"id": plant_id, "nom": updated.nom}

    @app.put(
        "/inventory/plants/{plant_id}/position",
        dependencies=[Depends(guard)],
        description=(
            "Pose une plante sur un plan (ADR 0017) : x et y en % du plan. La"
            " pièce ou la Zone sous le point décide de sa place ; la poser"
            " dans une autre pièce (ou une autre Zone) change sa pièce (sa"
            " Zone). Sortir ou rentrer une plante reste la Déclaration"
            " sortie ou rentrée. Même écriture atomique que l'Inventaire."
        ),
    )
    def plant_place(plant_id: str, payload: PositionInput) -> dict[str, object]:
        inventory = _writable_inventory()
        if inventory.get(plant_id) is None:
            raise HTTPException(status_code=404, detail="Unknown plant")
        try:
            plants, placed, label = place(
                list(inventory.raw_plants),
                plant_id,
                app.state.plans,
                payload.plan,
                payload.x,
                payload.y,
            )
            write_inventory(app.state.inventory_path, plants)
        except (PlacementError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        app.state.inventory = inventory.with_plants(plants)
        return {"id": plant_id, "piece": placed.piece, "zone": placed.zone, "lieu": label}

    @app.delete(
        "/inventory/plants/{plant_id}/position",
        status_code=204,
        dependencies=[Depends(guard)],
        description="Retire une plante du plan : elle revient dans « à placer » (ADR 0017).",
    )
    def plant_unplace(plant_id: str) -> None:
        inventory = _writable_inventory()
        if inventory.get(plant_id) is None:
            raise HTTPException(status_code=404, detail="Unknown plant")
        plants, _ = unplace(list(inventory.raw_plants), plant_id)
        write_inventory(app.state.inventory_path, plants)
        app.state.inventory = inventory.with_plants(plants)

    @app.post(
        "/inventory/photo-analysis",
        dependencies=[Depends(guard)],
        description=(
            "Préremplissage par photo (#21, ADR 0008) : la cascade vision"
            " propose jusqu'à trois espèces, chacune rattachée à sa Fiche"
            " espèce sourcée (ou null : espèce non documentée) et à une"
            " photo de référence de l'espèce (image {url, credit}, ou null :"
            " le navigateur la charge depuis sa source, rien n'est copié"
            " ici, #103). La photo envoyée n'est ni stockée ni journalisée."
        ),
    )
    def photo_analysis(payload: PhotoInput) -> dict[str, object]:
        try:
            image = base64.b64decode(payload.image, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=422, detail="image must be base64") from exc
        if len(image) > PHOTO_MAX_BYTES:
            raise HTTPException(status_code=413, detail="photo too large (4 MB max)")
        store = app.state.snapshot_store
        try:
            result = analyze_photo(image, payload.mime, app.state.settings)
        except LlmError as exc:
            appels_llm.enregistrer(store, appels_llm.VISION, exc)  # ADR 0011
            raise HTTPException(
                status_code=503,
                detail="Photo analysis unavailable: every vision link failed.",
            ) from exc
        appels_llm.enregistrer(store, appels_llm.VISION, result)  # ADR 0011
        fiches = _species_fiches(store)
        images = resolve_images([c.espece for c in result.candidats])
        candidats = [
            _candidat_payload(
                c.espece, c.nom_courant, c.confiance, rattacher(c.espece, fiches), images.get(c.espece)
            )
            for c in result.candidats
        ]
        return {"maillon": result.link, "candidats": candidats}

    @app.post(
        "/avis",
        dependencies=[Depends(guard)],
        description=(
            "L'Avis de l'expert (#110, ADR 0012) : une question sur une plante"
            " de l'Inventaire, photo optionnelle (jamais stockée ni journalisée)."
            " Garde-fou déterministe pour les cas graves (message fixe, sans"
            " modèle), plafond de 10 Avis par 24 h, fil de 5 échanges au plus."
            " La vision lit la photo, la cascade texte rédige l'Avis en trois"
            " blocs ; l'échange est conservé en texte seul."
        ),
    )
    def poser_avis(payload: AvisInput) -> dict[str, object]:
        store = app.state.snapshot_store
        inventory: Inventory | None = app.state.inventory
        thresholds = app.state.thresholds
        calendar = app.state.calendar
        if store is None or thresholds is None or inventory is None or calendar is None:
            raise HTTPException(
                status_code=503,
                detail="Avis surface unavailable until inventory, thresholds, calendar and store are loaded.",
            )
        if (payload.image is None) != (payload.mime is None):
            raise HTTPException(status_code=422, detail="image and mime go together")
        image: bytes | None = None
        if payload.image is not None:
            try:
                image = base64.b64decode(payload.image, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise HTTPException(status_code=422, detail="image must be base64") from exc
            if len(image) > PHOTO_MAX_BYTES:
                raise HTTPException(status_code=413, detail="photo too large (4 MB max)")
        try:
            return avis.poser_question(
                app.state.settings,
                inventory,
                store,
                thresholds,
                calendar,
                plant_id=payload.plante,
                question=payload.question,
                fil=payload.fil,
                image=image,
                mime=payload.mime,
            )
        except avis.AvisPlanteInconnue as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except avis.AvisFilComplet as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except avis.AvisFilAutrePlante as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except avis.AvisPlafondAtteint as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except avis.AvisIndisponible as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get(
        "/avis/{fil}",
        dependencies=[Depends(guard)],
        description=(
            "Les échanges d'un fil d'Avis, du plus ancien au plus récent (texte"
            " seul, #110). 404 pour un fil inconnu."
        ),
    )
    def avis_du_fil(fil: str) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="Avis surface unavailable until the store is loaded.")
        echanges = store.avis_du_fil(fil)
        if not echanges:
            raise HTTPException(status_code=404, detail="fil inconnu")
        return {
            "fil": fil,
            "echanges": echanges,
            "echanges_restants": max(0, avis.MAX_ECHANGES_PAR_FIL - len(echanges)),
        }

    @app.get(
        "/inventory/species-search",
        dependencies=[Depends(guard)],
        description=(
            "Voie manuelle de l'ajout (#103) : cherche une plante par nom"
            " courant ou latin (autocomplétion iNaturalist) et renvoie les"
            " mêmes candidats que l'analyse de photo - espèce latine propre,"
            " Fiche espèce rattachée (ou null), photo de référence. 503 si"
            " la source ne répond pas : l'UI garde alors le texte saisi."
        ),
    )
    def species_search(
        q: Annotated[str, Query(min_length=2, max_length=80)],
    ) -> dict[str, object]:
        try:
            trouvees = rechercher_especes(q)
        except RechercheIndisponible as exc:
            raise HTTPException(
                status_code=503, detail="Species search unavailable."
            ) from exc
        fiches = _species_fiches(app.state.snapshot_store)
        return {
            "candidats": [
                _candidat_payload(t.espece, t.nom_courant, None, rattacher(t.espece, fiches), t.image)
                for t in trouvees
            ]
        }

    @app.delete(
        "/inventory/plants/{plant_id}",
        status_code=204,
        dependencies=[Depends(guard)],
        description=(
            "Retire une plante de l'Inventaire (M3, grilling Q9) :"
            " l'historique (Déclarations, Conseils) n'est jamais touché -"
            " c'est une vérité (PRD F3). Écriture atomique + rechargement."
        ),
    )
    def plant_delete(plant_id: str) -> None:
        inventory = _writable_inventory()
        if inventory.get(plant_id) is None:
            raise HTTPException(status_code=404, detail="Unknown plant")
        plants = [p for p in inventory.raw_plants if p.id != plant_id]
        if not plants:
            raise HTTPException(
                status_code=422,
                detail="The inventory must keep at least one plant.",
            )
        write_inventory(app.state.inventory_path, plants)
        app.state.inventory = inventory.with_plants(plants)

    @app.post(
        "/inventory/species/refus",
        dependencies=[Depends(guard)],
        description=(
            "Refuse la Fiche espèce courante d'une espèce (ADR 0009, #65) :"
            " ajout seul, la révision précédente revient ou l'espèce redevient"
            " une Ébauche ; Hermes est réveillé pour une relance unique."
        ),
    )
    def species_refusal(payload: SpeciesRefusInput) -> dict[str, object]:
        from agentjardinier.enrichment import inventaire_recharge

        store = app.state.snapshot_store
        if store is None or not hasattr(store, "refuse_species_fiche"):
            raise HTTPException(status_code=503, detail="Memory not loaded")
        if not payload.motif.strip():
            raise HTTPException(status_code=422, detail="A refusal needs a motif.")
        try:
            courante = store.refuse_species_fiche(
                payload.espece, payload.motif, AUTEUR_ARNAUD, datetime.now(UTC)
            )
        except SpeciesError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if app.state.inventory is not None:
            app.state.inventory = inventaire_recharge(app.state.inventory, store.species_fiches())
        hermes_wake.planifier(app.state.settings, "refus", payload.espece, store)
        return {
            "espece": payload.espece,
            "ebauche": courante is None,
            "auteur_courant": None if courante is None else courante.auteur,
        }

    @app.get(
        "/alerts",
        dependencies=[Depends(guard)],
        description=(
            "Plantes hors zone (M3, E6) : consultation pure, miroir HTTP du"
            " tool MCP get_alerts - les alertes poussées restent côté Hermes"
            " (get_pending_alerts), l'UI reflète et ne pousse pas."
        ),
    )
    def alerts_read() -> dict[str, object]:
        surfaces = _read_surfaces()
        if surfaces is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Inventory surface unavailable until inventory, thresholds"
                    " and store are loaded."
                ),
            )
        store, thresholds, inventory, _calendar = surfaces
        return alerts_payload(store, inventory, thresholds)

    @app.get(
        "/calendar",
        dependencies=[Depends(guard)],
        description=(
            "Le calendrier de la semaine (tableau de bord) : échéances"
            " d'arrosage et d'engrais projetées jour par jour depuis la"
            " dernière Déclaration (en retard rapportées sur le premier"
            " jour, cohérentes avec les retards de /inventory), saison,"
            " fenêtres ouvertes et notes saisonnières du mois pour"
            " l'Inventaire. Sans Déclaration, aucune échéance n'est"
            " inventée (Mode dégradé). Lecture seule : l'UI reflète et ne"
            " pousse pas."
        ),
    )
    def calendar_read(
        debut: date | None = None,
        jours: Annotated[int, Query(ge=1, le=31)] = 7,
    ) -> dict[str, object]:
        surfaces = _read_surfaces()
        if surfaces is None:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Inventory surface unavailable until inventory, thresholds"
                    " and store are loaded."
                ),
            )
        store, _thresholds, inventory, calendar = surfaces
        now = datetime.now(UTC)
        return calendar_payload(
            store, inventory, calendar, now, debut or now.date(), jours
        )

    @app.get(
        "/activity",
        dependencies=[Depends(guard)],
        description=(
            "L'observatoire en un appel (M3, E6) : Sources vives (dernier"
            " polling = la Boucle tourne) et activité récente fusionnée"
            " (Déclarations, Sollicitations poussées, Conseils),"
            " antichronologique, plus les Relevés lumière du salon en"
            " chiffres (jamais d'image). Lecture seule."
        ),
    )
    def activity_read(limit: int = 30) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        now = datetime.now(UTC)
        sources = [_source_status(source, store) for source in SOURCES]
        dernier_polling = max(
            (s["last_snapshot"] for s in sources if s["last_snapshot"] is not None),
            default=None,
        )
        entrees = _activite_fusionnee(store, limit)
        return {
            "generated_at": now.isoformat(),
            "sources": sources,
            "dernier_polling": dernier_polling,
            "entrees": entrees,
            "lumiere": light_overview(store, now),
        }

    @app.get(
        "/solicitations",
        dependencies=[Depends(guard)],
        description=(
            "Le journal de pertinence (E7, ADR 0010) : les Sollicitations"
            " poussées et les Conseils demandés, chacun avec sa référence"
            " (S… / C…) et sa Notation en vigueur, les candidats"
            " multi-facteur (S4) et les comptages du Journal. Le chemin est"
            " /solicitations (et non /journal) : la page UI /journal est"
            " servie par le catch-all statique."
        ),
    )
    def journal_read() -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        return _journal_payload(store, datetime.now(UTC))

    @app.get(
        "/evaluation",
        dependencies=[Depends(guard)],
        description=(
            "Les critères S1-S4 sur la Période d'évaluation (ADR 0010) :"
            " pertinence et couverture, Conseils dangereux, proactivité par"
            " mois, cas multi-facteur, interruptions de service. Matière du"
            " verdict #23. Lecture seule."
        ),
    )
    def evaluation_read() -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        return evaluation_payload(
            store, app.state.settings.evaluation_start, datetime.now(UTC)
        )

    @app.post(
        "/notations",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Note une Sollicitation ou un Conseil demandé depuis l'UI (E7,"
            " ADR 0010) : pertinent, non_pertinent ou dangereux (motif"
            " obligatoire). Ajout seul : la plus récente fait foi. Un Conseil"
            " du récap se note avec le récap."
        ),
    )
    def notation_create(payload: NotationInput) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        try:
            return noter(
                store,
                payload.cible,
                payload.id,
                payload.note,
                payload.motif,
                "ui",
                datetime.now(UTC).isoformat(),
            )
        except JournalNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except JournalError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post(
        "/cas-multifacteur",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Confirme un candidat multi-facteur (S4, ADR 0010) avec la raison"
            " pour laquelle une règle Home Assistant ne l'aurait pas produit."
            " Ajout seul."
        ),
    )
    def cas_create(payload: CasInput) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        try:
            return confirmer_cas(
                store, payload.conseil_id, payload.raison, datetime.now(UTC).isoformat()
            )
        except JournalNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except JournalError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post(
        "/incidents",
        status_code=201,
        dependencies=[Depends(guard)],
        description=(
            "Déclare un Incident que l'app ne voit pas (ADR 0011) : Telegram"
            " muet, job parti sans message, Hermes qui invente. detail :"
            " ce qui s'est passé ; survenu_le : date ou instant ISO, maintenant"
            " par défaut. Ajout seul."
        ),
    )
    def incident_create(payload: IncidentInput) -> dict[str, object]:
        store = app.state.snapshot_store
        if store is None:
            raise HTTPException(status_code=503, detail="No persistence available yet.")
        try:
            return incidents.declarer(store, payload.detail, "ui", payload.survenu_le)
        except incidents.IncidentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get(
        "/illustrations/{cle}/{style}",
        dependencies=[Depends(guard)],
        description=(
            "L'illustration d'une espèce dans un style (aquarelle ou photo),"
            " générée une fois et stockée sur le volume de données. 404 tant"
            " qu'elle n'existe pas : l'UI garde alors le SVG."
        ),
    )
    def illustration_read(cle: str, style: str) -> FileResponse:
        service = app.state.illustrations
        if service is None or style not in STYLES or cle_espece(cle) != cle:
            raise HTTPException(status_code=404, detail="No such illustration")
        path = service.store.path(cle, style)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="No such illustration")
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})

    @app.post(
        "/illustrations/{cle}/regenerate",
        status_code=202,
        dependencies=[Depends(guard)],
        description=(
            "Relance la génération des deux illustrations d'une espèce de"
            " l'Inventaire (bouton « régénérer »). Les images actuelles sont"
            " supprimées ; le SVG reprend la place jusqu'à la nouvelle image."
        ),
    )
    def illustration_regenerate(cle: str) -> dict[str, str]:
        service = app.state.illustrations
        inventory = app.state.inventory
        if service is None or not service.enabled:
            raise HTTPException(status_code=503, detail="Image generation is not configured.")
        espece = next(
            (p.espece for p in (inventory.plants if inventory else []) if cle_espece(p.espece) == cle),
            None,
        )
        if espece is None:
            raise HTTPException(status_code=404, detail="No plant of this species")
        service.regenerate(espece)
        return {"cle": cle}

    # The UI static export (M3, #15): a GET catch-all declared BEFORE the
    # MCP mount. Explicit API routes above match first; POST /mcp falls
    # through to the transport (this catch-all is GET-only). GET /mcp now
    # answers 404 here instead of reaching the transport - its GET/SSE
    # surface is unused in the stateless JSON mode Hermes consumes. HEAD is
    # served too: Next.js prefetches with HEAD, which otherwise fell through
    # to the bearer-guarded MCP mount (401 on every nav link).
    if settings.static_dir is not None and Path(settings.static_dir).is_dir():

        @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
        def serve_ui(full_path: str) -> FileResponse:
            return _serve_static(Path(settings.static_dir), full_path)

    # The MCP surface (#12): five tools over the same stores/rules, mounted
    # LAST at "/" so FastAPI routes match first and the exact POST /mcp
    # lands on the transport with no redirect. Function-local import (this
    # module defines the payload helpers it reuses - no import cycle).
    from agentjardinier.mcp_server import mount_mcp

    mount_mcp(app)

    return app


def _serve_static(static_dir: Path, full_path: str) -> FileResponse:
    """Resolve one UI export file: exact path, then page.html, then dir index.

    Next.js static export writes one ``<page>.html`` per fixed route (the
    M3 routing decision): ``/plante`` resolves to ``plante.html``. Assets
    (``_next/...``, fonts) resolve as exact files. Traversal attempts are
    rejected by containment check before any read.

    Cache policy: content-hashed build assets (``_next/static/``) are
    immutable; everything else (pages, RSC ``.txt`` payloads, icon) must
    revalidate on every use, so a redeploy is seen at once instead of the
    browser replaying an old build from its heuristic cache. An unknown
    page gets the export's own ``404.html`` (themed), still status 404.
    """
    root = static_dir.resolve()
    relative = Path(full_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise HTTPException(status_code=404, detail="Not found")
    candidates = (
        (root / relative,),
        (root / f"{relative}.html",),
        (root / relative / "index.html",),
    )
    for (candidate,) in candidates:
        resolved = candidate.resolve()
        if root != resolved and root not in resolved.parents:
            continue  # containment check, never trust the request path
        if resolved.is_file():
            return FileResponse(resolved, headers={"Cache-Control": _cache_control(root, resolved)})
    not_found = root / "404.html"
    if not_found.is_file():
        return FileResponse(not_found, status_code=404, headers={"Cache-Control": _NO_CACHE})
    raise HTTPException(status_code=404, detail="Not found")


_NO_CACHE = "no-cache"
_IMMUTABLE = "public, max-age=31536000, immutable"


def _cache_control(root: Path, resolved: Path) -> str:
    """Immutable for Next.js content-hashed assets, revalidate for the rest."""
    parts = resolved.relative_to(root).parts
    if parts[:2] == ("_next", "static"):
        return _IMMUTABLE
    return _NO_CACHE


def states_payload(store: Any, thresholds: Thresholds) -> dict[str, object] | None:
    """The /states body (issue #4 arbitrage 5), shared by HTTP and MCP (#12).

    ``None`` means no snapshot exists yet: the polling loop has not run.
    """
    latest = latest_with_estimates(store.latest_per_entity())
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
    *,
    piece: str | None = None,
    inventory_path: Path | None = None,
    on_inventory: Callable[[Inventory], None] | None = None,
) -> dict[str, object]:
    """Validate, canonicalize and persist one Declaration (issue #8, #9).

    Shared by ``POST /declarations`` and the MCP tool ``declare_care``: one
    store, one canonicalization policy, no duplication.

    A ``rentree`` or ``sortie`` (ADR 0014) also moves the plant: the move is
    validated against the inventory contract BEFORE anything is recorded, then
    the Declaration is stored and the inventory written and swapped live
    (``on_inventory``). A refused move raises ``MovementError``, nothing is
    recorded.
    """
    if store is None:
        raise ValueError("No persistence available yet.")
    payload = DeclarationInput(
        plante=plante, type=declaration_type, date=date, note=note, piece=piece
    )
    movement_result: tuple[list[Plant], Plant, str] | None = None
    if payload.type in MOVEMENT_TYPES:
        if inventory is None or inventory_path is None or on_inventory is None:
            raise MovementError(
                "Inventaire non modifiable ici : la rentrée et la sortie déplacent"
                " la plante dans l'Inventaire."
            )
        movement_result = apply_movement(
            list(inventory.raw_plants), payload.plante, payload.type, payload.piece
        )
        try:
            inventory_from_yaml(serialize(movement_result[0]))  # validate first
        except ValueError as exc:
            raise MovementError(str(exc)) from exc
    inventory_resolved = (
        inventory.resolve_nom(payload.plante)
        if inventory is not None
        else payload.plante
    )
    declared_at = payload.date or datetime.now(UTC).isoformat()
    declaration_note = payload.note
    if movement_result is not None:
        arrivee = f"arrivée : {movement_result[2]}"
        declaration_note = f"{payload.note} ({arrivee})" if payload.note else arrivee
    declaration_id = store.create_declaration(
        plante=inventory_resolved,
        type_=payload.type,
        date_declaree=declared_at,
        note=declaration_note,
    )
    out: dict[str, object] = {
        "id": declaration_id,
        "plante": inventory_resolved,
        "type": payload.type,
        "date_declaree": declared_at,
        "note": declaration_note,
    }
    if movement_result is not None:
        plants, moved, label = movement_result
        write_inventory(inventory_path, plants)
        on_inventory(inventory.with_plants(plants))
        out["piece"] = moved.piece
        out["zone"] = moved.zone
        out["arrivee"] = label
    return out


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


def _jours_depuis(value: str, now: datetime) -> int | None:
    """Whole days since an ISO instant; None if unparsable (never invented)."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return max((now - parsed).days, 0)


def _slugify(nom: str) -> str:
    """A snake_case slug from a plant name (inventory id contract)."""
    decomposed = unicodedata.normalize("NFD", nom)
    ascii_only = "".join(c for c in decomposed if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_only.lower()).strip("_")
    return slug or "plante"


def _unique_slug(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    suffix = 2
    while f"{base}_{suffix}" in taken:
        suffix += 1
    return f"{base}_{suffix}"


def _plant_from_input(
    payload: PlantInput,
    plants: list[Plant],
    plant_id: str | None,
    fiches: list | None = None,
) -> Plant:
    """Validate a form payload into a Plant (same rules as the YAML load).

    ``plant_id`` None = creation: the slug is derived from the nom and made
    unique; otherwise it is kept stable (edition). The nom must stay unique
    case-insensitively across the OTHER plants - it is the canonical key of
    the Déclarations.
    """
    others = [p for p in plants if p.id != plant_id]
    if payload.nom.casefold() in {p.nom.casefold() for p in others}:
        raise HTTPException(
            status_code=409,
            detail="Duplicate plant nom (case-insensitive): the nom is the "
            "canonical key of the declarations.",
        )
    raw = {
        "id": plant_id or _unique_slug(_slugify(payload.nom), {p.id for p in plants}),
        "nom": payload.nom.strip(),
        "espece": payload.espece.strip(),
        "piece": payload.piece.strip(),
        "exigences": payload.exigences,
        "lumiere": payload.lumiere,
        "groupe": payload.groupe,
        "arrosage": payload.arrosage,
        "saisonnalite": payload.saisonnalite,
        "pot": payload.pot,
        "note": payload.note,
        "emplacement": payload.emplacement,
        "pot_matiere": payload.pot_matiere,
        "date_acquisition": payload.date_acquisition,
        "substrat": payload.substrat,
        "humidite_cible": payload.humidite_cible,
        "zone": payload.zone,
        "mode": payload.mode,
        "hivernage": payload.hivernage,
        "piece_hiver": payload.piece_hiver,
        "arrosage_exterieur": payload.arrosage_exterieur,
        "fragile_vent": payload.fragile_vent,
    }
    try:
        plant = plant_from_raw(raw, len(plants))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # ADR 0008: keep only the écarts to the species fiche; no fiche = Ébauche.
    return overrides_only(plant, rattacher(plant.espece, fiches or []))


def _pieces_payload(
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
) -> list[dict[str, object]]:
    """Every room a plant can live in: the measured thermostats, then the
    estimated rooms of config/rooms.yaml (ADR 0013)."""
    ids = [s.entity_id for s in SOURCES if s.kind == "climate"]
    ids += [room.id for room in estimated_rooms()]
    ids += [room.id for room in outdoor_rooms()]
    return [
        _piece_measures(SimpleNamespace(entity_id=i, label=room_label(i)), latest, thresholds)
        for i in ids
    ]


def _piece_measures(
    source: Any,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
) -> dict[str, object]:
    """One climate room: raw measures (no states - plants carry theirs) and
    the room's own threshold resolution, before any plant override - what an
    empty threshold in the form inherits (impeccable harden, 2026-11-29)."""
    room = thresholds.for_entity(source.entity_id)
    seuils = {
        "air_sec": room.air_sec,
        "air_humide": room.air_humide,
        "froid": room.froid,
        "chaud": room.chaud,
    }
    # An outdoor room lists its Zones: the form and the sortie need them.
    outdoor = {
        "exterieure": is_outdoor(source.entity_id),
        "zones": [
            {
                "id": zone.id,
                "label": zone.label,
                "exposition": zone.exposition,
                "abri": zone.abri,
            }
            for r in outdoor_rooms()
            if r.id == source.entity_id
            for zone in r.zones
        ],
    }
    row = latest.get(source.entity_id)
    if row is None:
        return {
            "entity_id": source.entity_id,
            "label": source.label,
            "last_snapshot": None,
            "measured": False,
            "estimee": is_estimated(source.entity_id),
            "measures": {"temperature": None, "humidity": None},
            "seuils": seuils,
            **outdoor,
        }
    horodatage, raw_state, attributes = row
    temperature, humidity = measures_from_attributes(raw_state, attributes)
    return {
        "entity_id": source.entity_id,
        "label": source.label,
        "last_snapshot": horodatage,
        "measured": temperature is not None or humidity is not None,
        "estimee": is_estimated(source.entity_id),
        "measures": {"temperature": temperature, "humidity": humidity},
        "seuils": seuils,
        **outdoor,
    }


def _source_status(source: Any, store: Any) -> dict[str, object]:
    """One Source's liveness: last snapshot + raw-state health (E6)."""
    row = store.latest_per_entity().get(source.entity_id)
    return {
        "entity_id": source.entity_id,
        "label": source.label,
        "kind": source.kind,
        "last_snapshot": row[0] if row is not None else None,
        "ok": row is not None and row[1] not in ("unavailable", "unknown"),
    }


def _plant_payload(
    plant: Plant,
    inventory: Inventory,
    thresholds: Thresholds,
    store: Any,
    calendar: Calendar,
    now: datetime,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> dict[str, object]:
    """One plant as the UI reads it (E2/E3): states, declarations, retards.

    States are computed per plant with the resolved thresholds (species >
    room > defaults) - two plants in one room can differ, that IS the
    dégradé mode. Every threshold key carries its source (plante / pièce /
    défaut) so the fiche can show the inheritance honestly.
    """
    row = plant_row(latest, plant)
    if row is None:
        horodatage = None
        temperature = None
        humidity = None
    else:
        horodatage, raw_state, attributes = row
        temperature, humidity = measures_from_attributes(raw_state, attributes)
    resolved = inventory.resolved_thresholds(plant, thresholds)
    room_states = compute_room_states(
        plant.piece, plant.nom, horodatage, temperature, humidity, resolved
    )
    previsions = forecast_states(plant, inventory, latest, thresholds)

    room = thresholds.for_entity(plant.piece)
    defaults = thresholds.defaults
    exigences: dict[str, dict[str, object]] = {}
    for key in ("air_sec", "air_humide", "froid", "chaud"):
        source = inventory.threshold_source(plant.id, key, thresholds)
        if source in ("plante", "espece"):
            value = getattr(plant.exigences, key)
        else:
            value = None
            if source == "piece" and getattr(room, key) == getattr(defaults, key):
                source = "defaut"
        exigences[key] = {"valeur": value, "source": source}
    fiche = inventory.fiche_of(plant.id)

    last_declarations = store.last_declaration_per_type(plant.nom)
    declarations: dict[str, object] = {}
    for declaration_type in _DECLARATION_TYPES:
        record = last_declarations.get(declaration_type)
        if record is None:
            declarations[declaration_type] = None
        else:
            declarations[declaration_type] = {
                "date": record[0],
                "jours": _jours_depuis(record[0], now),
            }
    retards = [
        {
            "type": retard.type_,
            "jours": retard.jours,
            "frequence_jours": retard.frequence_jours,
            # Days past the seasonal rhythm: the figure the UI shows, same
            # formula as recap.py and GET /calendar.
            "jours_retard": retard.jours - retard.frequence_jours,
        }
        for retard in due_care(
            plant,
            last_declarations,
            calendar,
            now,
            pluie_repousse_arrosage(plant, latest, thresholds, now) is not None,
        ).retards
    ]
    pluie = pluie_repousse_arrosage(plant, latest, thresholds, now)
    conseil = store.latest_advice(plant.nom)

    return {
        "id": plant.id,
        "nom": plant.nom,
        "espece": plant.espece,
        "piece": plant.piece,
        "pot": plant.pot,
        "note": plant.note,
        "a_documenter": plant.a_documenter,
        "lumiere": plant.lumiere,
        "groupe": plant.groupe,
        "arrosage": plant.arrosage,
        "saisonnalite": plant.saisonnalite,
        "emplacement": plant.emplacement,
        "pot_matiere": plant.pot_matiere,
        "date_acquisition": plant.date_acquisition,
        "substrat": plant.substrat,
        "humidite_cible": plant.humidite_cible,
        "zone": plant.zone,
        "mode": plant.mode,
        "hivernage": plant.hivernage,
        "piece_hiver": plant.piece_hiver,
        "arrosage_exterieur": plant.arrosage_exterieur,
        "fragile_vent": plant.fragile_vent,
        "position": (
            None if plant.position is None else {"x": plant.position[0], "y": plant.position[1]}
        ),
        "arrosage_frequence_jours": (
            calendar.arrosage_jours(plant.groupe, now.month) if plant.groupe is not None else None
        ),
        "fiche": (
            None
            if fiche is None
            else {
                "espece": fiche.espece,
                "nom_courant": fiche.nom_courant,
                "sources": list(fiche.urls),
                "citations": [
                    {"url": s.url, "verification": s.verification} for s in fiche.sources
                ],
                "revision_id": fiche.revision_id,
                "auteur": fiche.auteur,
                "revise_le": fiche.revise_le,
                "note": fiche.note,
                "hivernage": fiche.hivernage,
            }
        ),
        "exigences": exigences,
        "resolved": {
            "air_sec": resolved.air_sec,
            "air_humide": resolved.air_humide,
            "froid": resolved.froid,
            "chaud": resolved.chaud,
        },
        "etats": {
            "ids": sorted(room_states.states) + prevision_ids(previsions),
            "labels": [
                STATE_LABELS[state_id] for state_id in sorted(room_states.states)
            ]
            + prevision_labels(previsions),
        },
        # Forecast States of an outdoor plant with the figures behind them
        # (ADR 0014); empty for an indoor plant.
        "previsions": [
            {
                "id": etat.state_id,
                "label": PREVISION_LABELS[etat.state_id],
                "valeur": etat.valeur,
                "seuil": etat.seuil,
                "quand": etat.quand,
            }
            for etat in previsions
        ],
        "declarations": declarations,
        "retards": retards,
        # Rain postponing the watering advice of an outdoor plant (ADR 0014).
        "arrosage_repousse": (
            None
            if pluie is None
            else {"raison": pluie.raison, "mm": pluie.mm, "quand": pluie.quand}
        ),
        "conseil": (
            {"texte": conseil["texte"], "horodatage": conseil["horodatage"]}
            if conseil is not None
            else None
        ),
    }


def calendar_payload(
    store: Any,
    inventory: Inventory,
    calendar: Calendar,
    now: datetime,
    debut: date,
    jours: int,
) -> dict[str, object]:
    """The week calendar as the dashboard reads it: dues per day + the month.

    Échéances come from ``care.care_schedule`` (overdue = ``due_care`` on
    ``debut``); windows and notes reuse the guidance selection of
    ``alerts`` (same month rule, CURRENT inventory only). Per day: overdue
    first, then by plant name.
    """
    days = [debut + timedelta(days=offset) for offset in range(jours)]
    par_jour: dict[date, list] = {day: [] for day in days}
    for plant in inventory.plants:
        last_declarations = store.last_declaration_per_type(plant.nom)
        for echeance in care_schedule(
            plant, last_declarations, calendar, now, debut, jours
        ):
            par_jour[echeance.date].append(echeance)

    month = debut.month
    fenetres = []
    for action in calendar.fenetres:
        plantes = [
            {"id": plant.id, "nom": plant.nom}
            for plant in inventory.plants
            if any(a == action for a, _w in open_windows(plant, calendar, month))
        ]
        if plantes:
            fenetres.append({"action": action, "plantes": plantes})
    notes = []
    for plant in inventory.plants:
        note = open_note(plant, calendar, month)
        if note is not None:
            notes.append(
                {
                    "plante_id": plant.id,
                    "plante": plant.nom,
                    "texte": note.texte,
                    "fragile": note.fragile,
                }
            )

    return {
        "generated_at": now.isoformat(),
        "debut": debut.isoformat(),
        "jours": [
            {
                "date": day.isoformat(),
                "echeances": [
                    {
                        "plante_id": e.plant.id,
                        "plante": e.plant.nom,
                        "type": e.type_,
                        "en_retard": e.en_retard,
                        "jours_retard": e.jours_retard,
                    }
                    for e in sorted(
                        par_jour[day],
                        key=lambda e: (
                            not e.en_retard,
                            e.plant.nom.casefold(),
                            e.type_,
                        ),
                    )
                ],
            }
            for day in days
        ],
        "saison": calendar.saison_for(month),
        "fenetres": fenetres,
        "notes": notes,
    }


def _historique_fusionnee(plant: Plant, store: Any) -> list[dict[str, object]]:
    """Declarations + Conseils merged, antichronological (E3), page size 50."""
    entrees: list[dict[str, object]] = []
    for declaration in store.recent_declarations(plante=plant.nom, limit=50):
        entrees.append(
            {
                "type": "declaration",
                "date": declaration["date_declaree"],
                "declaration_type": declaration["type"],
                "note": declaration["note"],
                "texte": None,
            }
        )
    for conseil in store.recent_advice(plante=plant.nom, limit=50):
        entrees.append(
            {
                "type": "conseil",
                "date": conseil["horodatage"],
                "declaration_type": None,
                "note": None,
                "texte": conseil["texte"],
            }
        )
    entrees.sort(key=lambda entree: str(entree["date"]), reverse=True)
    return entrees


def _activite_fusionnee(store: Any, limit: int) -> list[dict[str, object]]:
    """Declarations + Sollicitations + Conseils merged, antichrono (E6)."""
    entrees: list[dict[str, object]] = []
    for declaration in store.recent_declarations(limit=limit):
        entrees.append(
            {
                "type": "declaration",
                "date": declaration["date_declaree"],
                "label": declaration["type"],
                "plante": declaration["plante"],
                "texte": declaration["note"],
            }
        )
    for sollicitation in store.recent_sollicitations(limit=limit):
        entrees.append(
            {
                "type": "sollicitation",
                "date": sollicitation["envoyee_le"],
                "label": sollicitation["type"],
                "plante": sollicitation["plante"],
                "texte": sollicitation["texte"],
            }
        )
    for conseil in store.recent_advice(limit=limit):
        entrees.append(
            {
                "type": "conseil",
                "date": conseil["horodatage"],
                "label": "conseil",
                "plante": conseil["plante"],
                "texte": conseil["texte"],
            }
        )
    entrees.sort(key=lambda entree: str(entree["date"]), reverse=True)
    return entrees[:limit]
