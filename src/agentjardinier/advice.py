"""Advice pipeline (issue #11, ADR 0002): the rules compute, the LLM formulates.

Locked verdict (grilling 2026-11-18, traced on the issue):

- One pipeline, ``GET /advice`` (bearer) with an optional plant parameter;
  the MCP tool ``get_advice`` (#12) mirrors this surface exactly.
- Inputs per plant: per-plant states (species > room > defaults, issue #9),
  the room's measures, the weather as raw context (M1 arbitrage 2), the
  inventory entry (identity, requirements, descriptive fields), the LAST
  declaration per type with the elapsed days WE compute, and today's date.
  The LLM receives everything and computes nothing.
- S2 upstream-strict: the prompt holds only verified data plus a strict
  system instruction (no dosages, no chemicals, signal over calendar, one
  action per plant). Downstream: a structural check only (non-empty text -
  the cascade already guarantees it, #10). No lexical filter (ADR 0002
  spirit: the text is not unit-tested).
- Every generated Conseil is stored in ``advice_log`` (id, horodatage,
  plante, winning link, text); no deletion ever.
- M5 enrichment (ADR 0010 as amended, issue #22): the prompt also carries,
  per plant, the overdue cares computed by the app (``care.due_care``), the
  calendar windows open this month (with the species guidance note), and
  for the camera room the 7-day light summary; the header flags a weather
  value outside the data bounds. These are the S4 factor families
  (``agentjardinier.facteurs``): stored with the Conseil next to its exact
  prompt and its ``origine`` (``demande`` or ``recap``).
- A plant outside the inventory never enters a Conseil: an unknown plant is
  an explicit error, not an improvised advice (PRD F4, structural).
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from agentjardinier import appels_llm, incidents, llm
from agentjardinier.calendar import Calendar
from agentjardinier.care import due_care
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.facteurs import (
    RELEVES_JOUR_MIN,
    FacteursPlante,
    LumiereResume,
    fenetres_ouvertes,
    is_candidate,
    lumiere_resume,
    meteo_marqueur,
)
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.outdoor import (
    PREVISION_LABELS,
    forecast_states,
    pluie_repousse_arrosage,
)
from agentjardinier.rooms import (
    is_outdoor,
    latest_with_estimates,
    plant_row,
    room_label,
    zone_by_id,
)
from agentjardinier.rules import (
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.settings import Settings
from agentjardinier.sources import IMAGE_ROOM, SOURCES
from agentjardinier.thresholds import Thresholds

DECLARATION_TYPES = ("arrosage", "rempotage", "taille", "bouturage", "engrais")

SYSTEM_INSTRUCTION = """Tu es le jardinier d'AgentJardinier. Tu FORMULES un Conseil en français à partir EXCLUSIVEMENT des données fournies ci-dessous. Tu ne calcules rien, tu n'inventes aucune mesure, aucune plante, aucun chiffre.

Règles absolues :
- une seule action par plante, la plus importante ; pas de liste de tâches ;
- jamais de dosage chiffré (engrais, amendement) : parle en fréquences et en signaux, jamais en quantités ;
- jamais de pesticide, fongicide ou remède chimique ;
- pour l'arrosage, le signal sensoriel (fraîcheur du substrat) prime sur le calendrier ;
- si les données ne justifient aucune action, dis-le en une phrase ;
- format : la date du jour en première ligne (copie celle des données), puis un court bloc par plante ;
- vocabulaire du projet : Conseil, État, Déclaration, Inventaire."""


class AdviceError(Exception):
    """Base class for advice-pipeline failures mapped to HTTP 503."""


class AdviceUnknownPlant(AdviceError):
    """The requested plant is not in the inventory (PRD F4, explicit error)."""


class AdviceNoSnapshots(AdviceError):
    """The polling loop has not stored any snapshot yet."""


def _parse_date(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def _days_since(value: str, now: datetime) -> int | None:
    parsed = _parse_date(value)
    if parsed is None:
        return None
    return max((now - parsed).days, 0)


def weather_context(latest: dict[str, tuple[str, str, dict[str, Any]]]) -> list[str]:
    """Raw weather measures as context lines (M1 arbitrage 2: no weather rule)."""
    for source in SOURCES:
        if source.kind != "weather":
            continue
        row = latest.get(source.entity_id)
        if row is None:
            return [
                f"Météo ({source.label}, {source.entity_id}) : aucune mesure ce cycle."
            ]
        horodatage, raw_state, attributes = row
        temperature = attributes.get("temperature")
        humidity = attributes.get("humidity")
        cloud = attributes.get("cloud_coverage")
        condition = raw_state
        return [
            f"Météo ({source.label}, {source.entity_id}, relevé {horodatage}) :",
            f"- condition {condition}, température {temperature} °C,"
            f" humidité {humidity} %, couverture nuageuse {cloud} %",
        ]
    return ["Météo : aucune source météo au registre."]


def _room_state_ids(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
) -> tuple[str, ...]:
    """The plant's active room States (resolved thresholds), sorted ids."""
    row = plant_row(latest, plant)
    if row is None:
        return ()
    horodatage, raw_state, attributes = row
    temperature, humidity = measures_from_attributes(raw_state, attributes)
    room_states = compute_room_states(
        plant.piece,
        plant.nom,
        horodatage,
        temperature,
        humidity,
        inventory.resolved_thresholds(plant, thresholds),
    )
    return tuple(sorted(room_states.states))


def _outdoor_lines(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
) -> list[str]:
    """What the LLM may know of an outdoor plant's place and the forecast.

    Only declared facts (zone, mode, hivernage) and the agent's own computed
    forecast States; nothing here is the model's own knowledge (ADR 0008).
    """
    if not is_outdoor(plant.piece):
        return []
    lines = ["Plante d'extérieur (déclarée par Arnaud) :"]
    found = zone_by_id(plant.zone)
    if found is not None:
        zone = found[1]
        details = [f"zone {zone.label}"]
        if zone.exposition:
            details.append(f"exposition {zone.exposition}")
        details.append(f"abri : {zone.abri.replace('_', ' ')}")
        lines.append("- " + ", ".join(details))
    if plant.mode:
        lines.append(f"- mode : {plant.mode.replace('_', ' ')}")
    if plant.hivernage:
        winter = f", pièce d'hiver {room_label(plant.piece_hiver)}" if plant.piece_hiver else ""
        lines.append(f"- hivernage : {plant.hivernage}{winter}")
    if plant.arrosage_exterieur:
        lines.append(f"- arrosage dehors : {plant.arrosage_exterieur}")
    previsions = forecast_states(plant, inventory, latest, thresholds)
    if previsions:
        for etat in previsions:
            seuil = "" if etat.seuil is None else f", seuil {etat.seuil:g}"
            lines.append(
                f"- prévision (calculée par l'agent) : {PREVISION_LABELS[etat.state_id]}"
                f" ({etat.valeur}{seuil})"
            )
    else:
        lines.append("- prévision (calculée par l'agent) : aucun risque météo détecté.")
    return lines


def plant_factors(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
    calendar: Calendar,
    last_declarations: dict[str, tuple[str, str | None]],
    lumiere: LumiereResume,
    meteo: str | None,
    now: datetime,
) -> tuple[FacteursPlante, list[str]]:
    """The plant's S4 factors and the prompt lines that carry them.

    A family only counts when its line reaches the LLM (ADR 0010).
    """
    lines: list[str] = []
    ebauche = plant.a_documenter or plant.groupe is None
    pluie = pluie_repousse_arrosage(plant, latest, thresholds, now)
    retards = due_care(
        plant, last_declarations, calendar, now, pluie is not None
    ).retards
    saison = fenetres_ouvertes(plant, calendar, now.month)
    if not ebauche:
        if pluie is not None:
            quand = (
                f"{pluie.mm:g} mm prévus"
                if pluie.raison == "prevue"
                else "pluie tombée récemment"
            )
            lines.append(
                f"Pluie (calculée par l'agent) : {quand} => le retard d'arrosage est"
                " repoussé, aucun arrosage n'est conseillé pour l'instant."
            )
        if retards:
            details = "; ".join(
                f"{r.type_} en retard, {r.jours} jour(s) depuis la dernière"
                f" Déclaration pour une fréquence de {r.frequence_jours} jour(s)"
                f" (saison {r.saison})"
                for r in retards
            )
            lines.append(f"Entretien (calculé par l'agent) : {details}.")
        else:
            lines.append("Entretien (calculé par l'agent) : rien en retard.")
        actions = [action for action in saison if action != "note"]
        parts = []
        if actions:
            parts.append(f"fenêtres ouvertes : {', '.join(actions)}")
        if "note" in saison:
            note = calendar.note_for(plant)
            parts.append(f"note de saison : {note.texte}")
        lines.append(
            "Saison (calendrier, ce mois) : "
            + ("; ".join(parts) if parts else "aucune fenêtre ouverte")
            + "."
        )
    light: LumiereResume | None = None
    if plant.piece == IMAGE_ROOM:
        light = lumiere
        prefix = "Lumière de la pièce (Relevés caméra, 7 derniers jours) :"
        if lumiere.releves_jour < RELEVES_JOUR_MIN:
            lines.append(
                f"{prefix} {lumiere.releves_jour} Relevé(s) soleil levé, pas assez"
                " pour conclure."
            )
        else:
            verdict = "pièce sombre de jour" if lumiere.active else "pièce éclairée de jour"
            lines.append(
                f"{prefix} {lumiere.releves_jour} Relevés soleil levé,"
                f" {round(lumiere.part * 100)} % en lumière naturelle"
                f" (seuil {round(lumiere.seuil * 100)} %) => {verdict}."
            )
    facteurs = FacteursPlante(
        climat=_room_state_ids(plant, inventory, latest, thresholds),
        entretien=tuple(r.type_ for r in retards) if not ebauche else (),
        lumiere=light,
        saison=saison,
        meteo=meteo,
    )
    return facteurs, lines


def plant_entry(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
    last_declarations: dict[str, tuple[str, str | None]],
    now: datetime,
    factor_lines: list[str] | None = None,
) -> str:
    """One plant's block: everything the LLM may know about it, nothing else."""
    resolved = inventory.resolved_thresholds(plant, thresholds)
    lines = [
        f"=== Plante « {plant.nom} » ({plant.espece}) — id {plant.id} ===",
        f"Pièce : {plant.piece}",
    ]
    row = plant_row(latest, plant)
    if row is None:
        lines.append("Mesures : aucune mesure ce cycle (entité absente du registre).")
    else:
        horodatage, raw_state, attributes = row
        temperature, humidity = measures_from_attributes(raw_state, attributes)
        if temperature is None and humidity is None:
            lines.append(
                f"Mesures : entité indisponible ce cycle (relevé {horodatage})."
            )
        else:
            lines.append(f"Relevé : {horodatage}")
            lines.append(
                f"Mesures : {temperature if temperature is not None else '?'} °C,"
                f" {humidity if humidity is not None else '?'} % HR"
            )
        room_states = compute_room_states(
            plant.piece,
            plant.nom,
            horodatage,
            temperature,
            humidity,
            resolved,
        )
        if room_states.states:
            labelled = ", ".join(
                f"{STATE_LABELS[state_id]} ({state_id})"
                for state_id in sorted(room_states.states)
            )
            lines.append(f"États actifs : {labelled}")
        else:
            lines.append("États actifs : aucun (la plante est dans sa zone).")
    lines.append(
        "Seuils de la plante (air_sec/air_humide/froid/chaud) :"
        f" {resolved.air_sec:g}/{resolved.air_humide:g}/{resolved.froid:g}/{resolved.chaud:g}"
    )
    if plant.a_documenter or plant.groupe is None:
        # An Ébauche (ADR 0008): the agent has no sourced fiche yet.
        lines.append(
            "Espèce non documentée dans la mémoire de l'agent : ne formule aucun"
            " conseil propre à l'espèce (arrosage, lumière, saison) ; t'en tenir"
            " aux États de la pièce et à l'historique, et dire que la fiche est"
            " en cours de recherche."
        )
        for label, value in (
            ("Lumière (déclarée)", plant.lumiere),
            ("Arrosage (déclaré)", plant.arrosage),
            ("Saisonnalité (déclarée)", plant.saisonnalite),
        ):
            if value:
                lines.append(f"{label} : {value}")
    else:
        lines.append(f"Lumière : {plant.lumiere} — Groupe : {plant.groupe}")
        lines.append(f"Arrosage : {plant.arrosage}")
        lines.append(f"Saisonnalité : {plant.saisonnalite}")
    if plant.pot:
        lines.append(f"Pot : {plant.pot}")
    lines.extend(_outdoor_lines(plant, inventory, latest, thresholds))
    lines.append("Dernières Déclarations :")
    known = 0
    for declaration_type in DECLARATION_TYPES:
        record = last_declarations.get(declaration_type)
        if record is None:
            continue
        date_declaree, note = record
        days = _days_since(date_declaree, now)
        suffix = f" (il y a {days} jour(s))" if days is not None else ""
        note_text = f", note : {note}" if note else ""
        lines.append(f"- {declaration_type} : {date_declaree}{suffix}{note_text}")
        known += 1
    if known < len(DECLARATION_TYPES):
        missing = [t for t in DECLARATION_TYPES if t not in last_declarations]
        lines.append(f"- aucune Déclaration connue pour : {', '.join(missing)}")
    if plant.note:
        lines.append(f"Note : {plant.note}")
    lines.extend(factor_lines or [])
    return "\n".join(lines)


def build_prompt(header_lines: list[str], entries: list[str]) -> str:
    return "\n".join(header_lines + entries)


def generate_advice(
    settings: Settings,
    inventory: Inventory,
    store: SqliteSnapshotStore,
    thresholds: Thresholds,
    calendar: Calendar,
    plant_id: str | None = None,
    *,
    transport: Any | None = None,
    now: datetime | None = None,
    origine: str = "demande",
) -> dict[str, Any]:
    """One Conseil: verified inputs -> cascade -> stored French text.

    ``origine`` is ``demande`` (asked by Arnaud) or ``recap`` (embedded in
    the weekly recap, rated with it - ADR 0010).
    """
    if plant_id is not None:
        # Contract "un nom/id de la liste": resolve noms, not just ids.
        plant = inventory.find(plant_id)
        if plant is None:
            raise AdviceUnknownPlant(
                f"plante '{plant_id}' hors Inventaire : aucun Conseil n'est"
                " formulé sur une plante non suivie (PRD F4)."
            )
        plants = [plant]
    else:
        plants = inventory.plants

    latest = latest_with_estimates(store.latest_per_entity())
    if not latest:
        raise AdviceNoSnapshots("no snapshot available yet")

    now = now or datetime.now(UTC)
    meteo = meteo_marqueur(latest, thresholds.meteo)
    lumiere = lumiere_resume(
        store.light_readings_since(now - timedelta(days=7)),
        thresholds.lumiere.part_jour_eclairee_min,
    )
    entries = []
    facteurs: dict[str, dict[str, Any]] = {}
    for plant in plants:
        last_declarations = store.last_declaration_per_type(plant.nom)
        plant_facteurs, factor_lines = plant_factors(
            plant,
            inventory,
            latest,
            thresholds,
            calendar,
            last_declarations,
            lumiere,
            meteo,
            now,
        )
        facteurs[plant.nom] = plant_facteurs.as_dict()
        entries.append(
            plant_entry(
                plant, inventory, latest, thresholds, last_declarations, now, factor_lines
            )
        )
    header = [f"Aujourd'hui : {now.date().isoformat()}."] + weather_context(latest)
    if meteo is not None:
        borne = (
            f"sous {thresholds.meteo.gel:g} °C"
            if meteo == "gel"
            else f"au-dessus de {thresholds.meteo.canicule:g} °C"
        )
        header.append(f"Météo hors plage : {meteo} (température {borne}).")
    prompt = build_prompt(header, entries)

    usage = appels_llm.usage_conseil(origine)
    try:
        result = llm.generate(SYSTEM_INSTRUCTION, prompt, settings, transport=transport)
    except llm.LlmError as exc:
        # ADR 0011: an exhausted cascade is an Incident and a journalled call;
        # the caller still gets the explicit error (never invented text).
        appels_llm.enregistrer(store, usage, exc, now=now)
        incidents.enregistrer(store, incidents.CASCADE_LLM, f"Conseil ({origine}) : {exc}", now=now)
        raise
    appels_llm.enregistrer(store, usage, result, now=now)
    horodatage = now.isoformat()
    advice_id = store.create_advice(
        # Canonical key: every reader filters on the nom, never the id.
        plante=plants[0].nom if plant_id is not None else None,
        maillon=result.link,
        texte=result.text,
        horodatage=horodatage,
        origine=origine,
        prompt=prompt,
        facteurs=facteurs,
    )
    return {
        "id": advice_id,
        "horodatage": horodatage,
        # Echo the canonical nom, like the stored key (never the raw input).
        "plante": plants[0].nom if plant_id is not None else None,
        "maillon": result.link,
        "conseil": result.text,
        "facteurs": facteurs,
        "candidat": is_candidate(facteurs),
    }
