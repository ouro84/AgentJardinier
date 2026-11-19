"""MCP server surface (issues #12, #14, #25, ADR 0004): seven tools.

Locked verdicts (grillings 2026-11-18 and 2026-11-19, traced on the issues):

- Mounted on the same FastAPI app (one container, ADR 0003) at ``POST
  /mcp``, behind the same ``API_BEARER_TOKEN`` - zero new secret (decision
  of Arnaud; the token lives in the Hermes IHM config, Arnaud's gesture).
- Seven tools over the same stores/rules: ``get_states`` (mirror of GET
  /states), ``get_alerts`` (consultation of plants out of zone, no side
  effect), ``get_advice`` (mirror of GET /advice), ``declare_care`` (same
  store + canonical resolution as POST /declarations), ``get_history``
  (last 20 + latest per type), ``get_pending_alerts`` (#14: the PUSHED
  side - returns the Sollicitations due now and journals them, which
  starts the silence windows; the hourly Hermes job is its caller), and
  ``get_recap`` (#25: the weekly recap text, journal too; the Sunday job
  is its caller).
- Tool descriptions carry the canonical plant names and the five care
  types, generated from the inventory at startup - that is what guides
  the Hermes LLM toward exact names instead of "le pothos".
- No new table, no duplicated logic: everything goes through the same
  stores/rules as the HTTP surfaces (a second door of the same house).
- SDK pinned to the v1 maintenance line (``mcp<2``): the 2.x rewrite drags
  httpx2 and OpenTelemetry - out of the ADR 0003 slim discipline for the
  PoC; the migration guide is upstream when we ever follow.
"""

import hmac
from datetime import UTC, datetime

from fastapi import FastAPI
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import SecretStr
from starlette.requests import Headers
from starlette.responses import JSONResponse

_DECLARATION_TYPES = "arrosage, rempotage, taille, bouturage, engrais"

# Hermes joins via localhost (same NAS, host network). The endpoint is
# bearer-protected anyway; this is defense in depth against DNS rebinding.
_HOST_SECURITY = TransportSecuritySettings(
    allowed_hosts=["localhost", "127.0.0.1", "localhost:8125", "127.0.0.1:8125"],
)


def bearer_protected(asgi_app, api_bearer_token: SecretStr):
    """ASGI wrapper: same bearer, constant-time compare, 401, no echoes.

    Also restores the leading slash eaten by ``Mount('/')`` (the MCP route
    is ``/mcp`` inside the sub-app; the mount passes ``mcp``).
    """
    expected = api_bearer_token.get_secret_value()

    async def wrapped(scope, receive, send):
        if scope["type"] != "http":
            await asgi_app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        provided = headers.get("authorization", "")
        ok = provided.startswith("Bearer ") and hmac.compare_digest(
            provided[len("Bearer "):].encode(), expected.encode()
        )
        if not ok:
            response = JSONResponse({"detail": "Unauthorized"}, status_code=401)
            await response(scope, receive, send)
            return
        scope = dict(scope)
        path = scope.get("path", "")
        if path and not path.startswith("/"):
            scope["path"] = "/" + path
        await asgi_app(scope, receive, send)

    return wrapped


def alerts_payload(store, inventory, thresholds) -> dict:
    """Plants with at least one active state - a consultation, not pushes."""
    latest = store.latest_per_entity()
    if not latest:
        return {"erreur": "aucun snapshot disponible"}
    from agentjardinier.rules import (
        STATE_LABELS,
        compute_room_states,
        measures_from_attributes,
    )

    plantes = []
    for plant in inventory.plants:
        row = latest.get(plant.piece)
        if row is None:
            continue
        horodatage, raw_state, attributes = row
        temperature, humidity = measures_from_attributes(raw_state, attributes)
        resolved = inventory.resolved_thresholds(plant, thresholds)
        room_states = compute_room_states(
            plant.piece, plant.nom, horodatage, temperature, humidity, resolved
        )
        if not room_states.states:
            continue
        plantes.append(
            {
                "id": plant.id,
                "nom": plant.nom,
                "espece": plant.espece,
                "piece": plant.piece,
                "etats": {
                    "ids": sorted(room_states.states),
                    "labels": [
                        STATE_LABELS[state_id]
                        for state_id in sorted(room_states.states)
                    ],
                },
            }
        )
    return {
        "plantes": plantes,
        "note": "consultation ; les alertes poussées passent par get_pending_alerts (#14)",
    }


def history_payload(store, plante: str | None) -> dict:
    """Last 20 declarations (plant optional) + latest per type when targeted."""
    payload: dict = {
        "declarations": store.recent_declarations(plante=plante, limit=20)
    }
    if plante is not None:
        latest = store.last_declaration_per_type(plante)
        payload["derniere_par_type"] = {
            declaration_type: {"date_declaree": record[0], "note": record[1]}
            for declaration_type, record in sorted(latest.items())
        }
    return payload


def mount_mcp(app: FastAPI) -> None:
    """Build the five tools over app.state and mount the server at /mcp."""
    inventory = app.state.inventory
    plant_names = (
        ", ".join(plant.nom for plant in inventory.plants)
        if inventory is not None
        else "(Inventaire non chargé)"
    )

    mcp = FastMCP(
        "agentjardinier",
        instructions=(
            "Toolset jardinier d'AgentJardinier. Réponses courtes en français,"
            " un bloc par plante, vocabulaire du glossaire (Conseil, État,"
            " Déclaration, Inventaire). Relie le texte des Conseils tel quel."
        ),
        stateless_http=True,
        json_response=True,
        transport_security=_HOST_SECURITY,
    )

    @mcp.tool(
        description=(
            "États courants par pièce (4 climats mesurées) et météo brute."
            " Consultation pure."
        )
    )
    def get_states() -> dict:
        # Function-local import: app.py imports this module (no cycle).
        from agentjardinier.app import states_payload

        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        if store is None or thresholds is None:
            return {"erreur": "aucun snapshot disponible"}
        payload = states_payload(store, thresholds)
        if payload is None:
            return {"erreur": "aucun snapshot disponible"}
        return payload

    @mcp.tool(
        description=(
            "Plantes hors zone (au moins un État actif : air sec, air"
            " humide, froid, chaud), avec leurs ids d'État. Consultation"
            " pure, sans effet de bord - les alertes poussées passent par"
            " get_pending_alerts."
        )
    )
    def get_alerts() -> dict:
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        if store is None or thresholds is None or inventory is None:
            return {"erreur": "surfaces non chargées"}
        return alerts_payload(store, inventory, thresholds)

    @mcp.tool(
        description=(
            "Sollicitations à pousser maintenant (polling horaire M2b,"
            " verdicts #14/#26) : plantes hors zone, entretiens en retard,"
            " consignes météo, guidance saisonnière. EFFET DE BORD : chaque"
            " appel journalise l'envoi dans sollicitations_log et démarre la"
            " fenêtre de silence anti-spam - réservé au job de polling ;"
            " pour une consultation sans effet de bord, utiliser"
            " get_alerts. Relaye chaque Sollicitation telle quelle : un"
            " message par Sollicitation, jamais fusionnées ni résumées."
        )
    )
    def get_pending_alerts() -> dict:
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        calendar = app.state.calendar
        if (
            store is None
            or thresholds is None
            or inventory is None
            or calendar is None
        ):
            return {"erreur": "surfaces non chargées"}
        from agentjardinier.alerts import pending_payload

        return pending_payload(
            inventory, thresholds, calendar, store, datetime.now(UTC)
        )

    @mcp.tool(
        description=(
            "Le récap hebdomadaire (job du dimanche 19h, verdict #25) :"
            " entretiens dus, plantes hors zone, guidance saisonnière, la"
            " semaine écoulée, un Conseil de la semaine et l'action qui"
            " compte. Appel LLM inclus (timeout du job >= 400 s) ;"
            " journalise l'envoi (sollicitations_log). Relaye le texte tel"
            " quel : c'est le récap hebdomadaire."
        )
    )
    def get_recap() -> dict:
        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        calendar = app.state.calendar
        if (
            store is None
            or thresholds is None
            or inventory is None
            or calendar is None
        ):
            return {"erreur": "surfaces non chargées"}
        from agentjardinier.recap import recap_payload

        return recap_payload(
            inventory,
            thresholds,
            calendar,
            store,
            datetime.now(UTC),
            app.state.settings,
        )

    @mcp.tool(
        description=(
            "Le Conseil du jardinier : français, daté, une action par"
            " plante. Sans argument : tout l'Inventaire"
            f" ({plant_names}). Avec plante : un seul nom/id de cette liste."
        )
    )
    def get_advice(plante: str | None = None) -> dict:
        from agentjardinier.advice import (
            AdviceNoSnapshots,
            AdviceUnknownPlant,
            generate_advice,
        )

        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        if store is None or thresholds is None or inventory is None:
            return {"erreur": "surfaces non chargées"}
        try:
            return generate_advice(
                settings=app.state.settings,
                inventory=inventory,
                store=store,
                thresholds=thresholds,
                plant_id=plante,
            )
        except AdviceUnknownPlant as exc:
            return {"erreur": str(exc)}
        except AdviceNoSnapshots:
            return {"erreur": "aucun snapshot disponible"}
        except Exception as exc:  # noqa: BLE001 - LlmError: explicit, no text
            return {"erreur": f"cascade LLM épuisée : {exc}"}

    @mcp.tool(
        description=(
            "Déclare un entretien réalisé (glossaire : Déclaration). Types"
            f" fermés au produit : {_DECLARATION_TYPES} - le champ reste"
            " libre en schéma. plante : un nom canonique parmi"
            f" {plant_names}. date ISO8601 optionnelle (défaut : maintenant)."
        )
    )
    def declare_care(
        plante: str,
        type: str,  # noqa: A002 - the product vocabulary names it "type"
        date: str | None = None,
        note: str | None = None,
    ) -> dict:
        from agentjardinier.app import register_declaration

        try:
            return register_declaration(
                app.state.snapshot_store,
                inventory,
                plante,
                type,
                date,
                note,
            )
        except ValueError as exc:
            return {"erreur": str(exc)}

    @mcp.tool(
        description=(
            "Historique des Déclarations : les 20 dernières (plante"
            " optionnelle parmi les noms canoniques) et, pour une plante"
            " ciblée, la dernière Déclaration par type."
        )
    )
    def get_history(plante: str | None = None) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        return history_payload(store, plante)

    # session_manager exists only after streamable_http_app() (lazy init).
    # Default streamable path is /mcp: mounted last at "/", the exact POST
    # /mcp answers with no redirect (a redirect would drop headers for
    # non-following clients); FastAPI routes match before this catch-all.
    mcp_app = mcp.streamable_http_app()
    app.state.mcp_session_manager = mcp.session_manager
    app.mount("/", bearer_protected(mcp_app, app.state.settings.api_bearer_token))
