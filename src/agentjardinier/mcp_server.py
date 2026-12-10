"""MCP server surface (issues #12, #14, #22, #25, #65, ADR 0004/0009/0010): twelve tools.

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
- ``rate`` (#22, ADR 0010): Hermes writes the Notation Arnaud gives in
  reply to a relayed message, found by the reference that ends every
  relayed text (``réf. S…`` for a Sollicitation, ``réf. C…`` for an asked
  Conseil). Same entry point as the UI (``journal.noter``), channel
  ``hermes``; an unreadable reference is an error, never a guess.
- ``get_evaluation`` (#22, ADR 0010): read-only S1-S4 over the Période
  d'évaluation, same payload as ``GET /evaluation``.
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

from agentjardinier.journal import (
    JournalError,
    JournalNotFound,
    avec_reference,
    noter,
    parse_reference,
    reference,
)
from agentjardinier.light import light_overview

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


def history_payload(store, plante: str | None, now: datetime | None = None) -> dict:
    """Last 20 declarations (plant optional) + latest per type when targeted,
    plus the salon Relevés lumière (M4, issue #20)."""
    payload: dict = {
        "declarations": store.recent_declarations(plante=plante, limit=20),
        "lumiere_salon": light_overview(store, now or datetime.now(UTC)),
    }
    if plante is not None:
        latest = store.last_declaration_per_type(plante)
        payload["derniere_par_type"] = {
            declaration_type: {"date_declaree": record[0], "note": record[1]}
            for declaration_type, record in sorted(latest.items())
        }
    return payload


def _journal_job_call(store, tool: str) -> None:
    """Journal a Hermes job call before anything else (ADR 0010).

    The call itself proves the job ran (service continuity), even when
    the surfaces are not loaded or nothing is due.
    """
    if store is not None:
        store.record_job_call(tool, datetime.now(UTC).isoformat())


def mount_mcp(app: FastAPI) -> None:
    """Build the tools over app.state and mount the server at /mcp."""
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
        from agentjardinier.alerts import alerts_payload

        store = app.state.snapshot_store
        thresholds = app.state.thresholds
        # Read at call time: the UI write path (M3) swaps app.state.inventory
        # on every validated write - tools must never serve a stale inventory.
        inventory = app.state.inventory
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
        _journal_job_call(store, "get_pending_alerts")
        thresholds = app.state.thresholds
        calendar = app.state.calendar
        inventory = app.state.inventory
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
        _journal_job_call(store, "get_recap")
        thresholds = app.state.thresholds
        calendar = app.state.calendar
        inventory = app.state.inventory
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
        inventory = app.state.inventory
        calendar = app.state.calendar
        if store is None or thresholds is None or inventory is None or calendar is None:
            return {"erreur": "surfaces non chargées"}
        try:
            result = generate_advice(
                settings=app.state.settings,
                inventory=inventory,
                store=store,
                thresholds=thresholds,
                calendar=calendar,
                plant_id=plante,
            )
        except AdviceUnknownPlant as exc:
            return {"erreur": str(exc)}
        except AdviceNoSnapshots:
            return {"erreur": "aucun snapshot disponible"}
        except Exception as exc:  # noqa: BLE001 - LlmError: explicit, no text
            return {"erreur": f"cascade LLM épuisée : {exc}"}
        # An asked Conseil is rated on its own: its text ends with its
        # reference (ADR 0010).
        result["ref"] = reference("conseil", result["id"])
        result["conseil"] = avec_reference(result["conseil"], "conseil", result["id"])
        return result

    @mcp.tool(
        description=(
            "Enregistre la Notation qu'Arnaud donne en répondant à un message"
            " relayé (ADR 0010). ref : la référence en fin du message auquel"
            " il répond (« réf. S412 » pour une Sollicitation, « réf. C87 »"
            " pour un Conseil demandé) ; recopie-la, ne devine jamais l'item :"
            " sans référence lisible, demande-la à Arnaud. note : pertinent,"
            " non_pertinent ou dangereux. motif : obligatoire pour dangereux,"
            " les mots d'Arnaud sans reformulation. Re-noter remplace la note"
            " en vigueur (rien ne s'efface)."
        )
    )
    def rate(ref: str, note: str, motif: str | None = None) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        try:
            cible, cible_id = parse_reference(ref)
            return noter(
                store, cible, cible_id, note, motif, "hermes", datetime.now(UTC).isoformat()
            )
        except (JournalError, JournalNotFound) as exc:
            return {"erreur": str(exc)}

    @mcp.tool(
        description=(
            "Déclare un Incident qu'Arnaud signale et que l'app ne voit pas"
            " (ADR 0011) : pas de récap reçu, Telegram muet, job parti sans"
            " message, réponse inventée. detail : ses mots, sans reformuler."
            " survenu_le : la date (AAAA-MM-JJ) s'il en donne une, sinon"
            " rien (maintenant). Confirme en une ligne. Les pannes de l'app"
            " elle-même (HA, cascade LLM, réveil) sont déjà journalisées :"
            " ne les déclare pas."
        )
    )
    def report_incident(detail: str, survenu_le: str | None = None) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        from agentjardinier import incidents

        try:
            return incidents.declarer(store, detail, "hermes", survenu_le)
        except incidents.IncidentError as exc:
            return {"erreur": str(exc)}

    @mcp.tool(
        description=(
            "Où en est le PoC : les critères S1-S4 sur la Période"
            " d'évaluation (ADR 0010). S1 pertinence (>= 90 %, valide à partir"
            " de 80 % de couverture), S2 Conseils dangereux (0), S3 Conseils"
            " proactifs actionnables (>= 1 par mois), S4 cas multi-facteur"
            " (>= 1), et les interruptions de service. Lecture seule : résume"
            " en quelques lignes, chiffres exacts."
        )
    )
    def get_evaluation() -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        from agentjardinier.evaluation import evaluation_payload

        return evaluation_payload(
            store, app.state.settings.evaluation_start, datetime.now(UTC)
        )

    @mcp.tool(
        description=(
            "Déclare un entretien réalisé (glossaire : Déclaration). Types"
            f" fermés au produit : {_DECLARATION_TYPES} - le champ reste"
            " libre en schéma. Une brumisation n'est PAS un arrosage : ne la"
            " déclare pas. plante : un nom canonique parmi"
            f" {plant_names}. date ISO8601 optionnelle (défaut : maintenant) :"
            " pour un soin fait avant aujourd'hui, passe TOUJOURS la date."
            " Déplacements d'une plante en pot (ADR 0014) : type rentree"
            " (piece = pièce d'intérieur d'arrivée, défaut : sa pièce d'hiver)"
            " ou sortie (piece = id de la Zone d'arrivée, obligatoire) ;"
            " l'Inventaire est mis à jour, la plante change de climat."
        )
    )
    def declare_care(
        plante: str,
        type: str,  # noqa: A002 - the product vocabulary names it "type"
        date: str | None = None,
        note: str | None = None,
        piece: str | None = None,
    ) -> dict:
        from agentjardinier.app import register_declaration
        from agentjardinier.movement import MovementError

        def swap(fresh) -> None:
            app.state.inventory = fresh

        try:
            return register_declaration(
                app.state.snapshot_store,
                app.state.inventory,
                plante,
                type,
                date,
                note,
                piece=piece,
                inventory_path=app.state.inventory_path,
                on_inventory=swap,
            )
        except (ValueError, MovementError) as exc:
            return {"erreur": str(exc)}

    @mcp.tool(
        description=(
            "Historique des Déclarations : les 20 dernières (plante"
            " optionnelle parmi les noms canoniques) et, pour une plante"
            " ciblée, la dernière Déclaration par type. Inclut les Relevés"
            " lumière du salon (dernier relevé, heures sombres / lumière"
            " naturelle / artificielle et luminance relative sur 24 h et 7 j)."
        )
    )
    def get_history(plante: str | None = None) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        return history_payload(store, plante)

    _mount_species_tools(mcp, app)

    # session_manager exists only after streamable_http_app() (lazy init).
    # Default streamable path is /mcp: mounted last at "/", the exact POST
    # /mcp answers with no redirect (a redirect would drop headers for
    # non-following clients); FastAPI routes match before this catch-all.
    mcp_app = mcp.streamable_http_app()
    app.state.mcp_session_manager = mcp.session_manager
    app.mount("/", bearer_protected(mcp_app, app.state.settings.api_bearer_token))


def _fiche_resume(fiche) -> dict | None:
    if fiche is None:
        return None
    return {
        "espece": fiche.espece,
        "auteur": fiche.auteur,
        "revision_id": fiche.revision_id,
        "revise_le": fiche.revise_le,
    }


def _mount_species_tools(mcp: FastMCP, app: FastAPI) -> None:
    """Hermes enriches the sourced memory (ADR 0009, issue #65): read the
    gaps, write a verified revision, relay Arnaud's refusal. Every write
    recomputes the effective Inventory at once (an Ébauche is lifted or
    comes back without restart)."""
    import httpx

    from agentjardinier import hermes_wake
    from agentjardinier.enrichment import (
        SCHEMA_FICHE,
        inventaire_recharge,
        lacunes,
        methode,
    )
    from agentjardinier.source_check import verifier_fiche
    from agentjardinier.species import AUTEUR_ARNAUD, AUTEUR_HERMES, SpeciesError

    def _recharger() -> None:
        store = app.state.snapshot_store
        if app.state.inventory is not None:
            app.state.inventory = inventaire_recharge(app.state.inventory, store.species_fiches())

    @mcp.tool(
        description=(
            "Espèces qui attendent une Fiche espèce sourcée, avec la méthode de"
            " rédaction et le schéma attendu. a_documenter : Ébauches à documenter"
            " (motifs_refus non vide = relance après un refus d'Arnaud, traite le"
            " motif). noms_a_preciser : nom non latin, NE RÉDIGE RIEN, demande le"
            " nom latin à Arnaud. a_reprendre : révision refusée d'une fiche"
            " existante, à reprendre une fois. sur_demande : deux refus, ne"
            " retente que si Arnaud le demande. Consultation pure."
        )
    )
    def get_species_gaps() -> dict:
        store = app.state.snapshot_store
        inventory = app.state.inventory
        if store is None or inventory is None:
            return {"erreur": "surfaces non chargées"}
        try:
            texte = methode()
        except OSError:
            return {"erreur": "méthode de rédaction introuvable dans l'image"}
        return {
            **lacunes(inventory, store.species_refusals()),
            "methode": texte,
            "schema": SCHEMA_FICHE,
        }

    @mcp.tool(
        description=(
            "Écrit une révision de Fiche espèce (création ou révision), auteur"
            " hermes, en ajout seul. fiche : objet au schéma servi par"
            " get_species_gaps. L'app ouvre chaque source : au moins 2 domaines"
            " distincts et au moins 2 sources vérifiées, sinon rien n'est écrit et"
            " l'erreur dit pourquoi. La fiche fait foi aussitôt. Réponse :"
            " plantes_couvertes et statut de chaque source, à résumer à Arnaud."
        )
    )
    def write_species_fiche(fiche: dict) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        try:
            with httpx.Client() as client:
                verifiee = verifier_fiche(client, fiche)
            ecrite = store.create_species_revision(verifiee, AUTEUR_HERMES, datetime.now(UTC))
        except SpeciesError as exc:
            return {"erreur": str(exc)}
        _recharger()
        inventory = app.state.inventory
        couvertes = (
            [
                plant.nom
                for plant in inventory.plants
                if (f := inventory.fiche_of(plant.id)) is not None
                and f.revision_id == ecrite.revision_id
            ]
            if inventory is not None
            else []
        )
        return {
            "espece": ecrite.espece,
            "revision_id": ecrite.revision_id,
            "plantes_couvertes": couvertes,
            "sources": [
                {"url": s.url, "verification": s.verification} for s in ecrite.sources
            ],
        }

    @mcp.tool(
        description=(
            "Refuse la Fiche espèce courante d'une espèce, à la demande d'Arnaud"
            " seulement, avec son motif. La révision refusée cesse de faire foi :"
            " la précédente revient, ou l'espèce redevient une Ébauche. Rien"
            " n'est effacé."
        )
    )
    def refuse_species_fiche(espece: str, motif: str) -> dict:
        store = app.state.snapshot_store
        if store is None:
            return {"erreur": "surfaces non chargées"}
        try:
            courante = store.refuse_species_fiche(espece, motif, AUTEUR_ARNAUD, datetime.now(UTC))
        except SpeciesError as exc:
            return {"erreur": str(exc)}
        _recharger()
        # Q3c: the refused species is served once more - wake the job.
        hermes_wake.planifier(app.state.settings, "refus", espece, store)
        return {
            "espece": espece,
            "ebauche": courante is None,
            "fiche_courante": _fiche_resume(courante),
        }
