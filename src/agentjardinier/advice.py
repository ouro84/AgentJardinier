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
- A plant outside the inventory never enters a Conseil: an unknown plant is
  an explicit error, not an improvised advice (PRD F4, structural).
"""

from datetime import UTC, datetime
from typing import Any

from agentjardinier import llm
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.rules import (
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.settings import Settings
from agentjardinier.sources import SOURCES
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


def plant_entry(
    plant: Plant,
    inventory: Inventory,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
    thresholds: Thresholds,
    last_declarations: dict[str, tuple[str, str | None]],
    now: datetime,
) -> str:
    """One plant's block: everything the LLM may know about it, nothing else."""
    resolved = inventory.resolved_thresholds(plant, thresholds)
    lines = [
        f"=== Plante « {plant.nom} » ({plant.espece}) — id {plant.id} ===",
        f"Pièce : {plant.piece}",
    ]
    row = latest.get(plant.piece)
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
    return "\n".join(lines)


def build_prompt(header_lines: list[str], entries: list[str]) -> str:
    return "\n".join(header_lines + entries)


def generate_advice(
    settings: Settings,
    inventory: Inventory,
    store: SqliteSnapshotStore,
    thresholds: Thresholds,
    plant_id: str | None = None,
    *,
    transport: Any | None = None,
) -> dict[str, Any]:
    """One Conseil: verified inputs -> cascade -> stored French text."""
    if plant_id is not None:
        plant = inventory.get(plant_id)
        if plant is None:
            raise AdviceUnknownPlant(
                f"plante '{plant_id}' hors Inventaire : aucun Conseil n'est"
                " formulé sur une plante non suivie (PRD F4)."
            )
        plants = [plant]
    else:
        plants = inventory.plants

    latest = store.latest_per_entity()
    if not latest:
        raise AdviceNoSnapshots("no snapshot available yet")

    now = datetime.now(UTC)
    entries = [
        plant_entry(
            plant,
            inventory,
            latest,
            thresholds,
            store.last_declaration_per_type(plant.nom),
            now,
        )
        for plant in plants
    ]
    header = [f"Aujourd'hui : {now.date().isoformat()}."] + weather_context(latest)
    prompt = build_prompt(header, entries)

    result = llm.generate(SYSTEM_INSTRUCTION, prompt, settings, transport=transport)
    horodatage = now.isoformat()
    advice_id = store.create_advice(
        plante=plant_id,
        maillon=result.link,
        texte=result.text,
        horodatage=horodatage,
    )
    return {
        "id": advice_id,
        "horodatage": horodatage,
        "plante": plant_id,
        "maillon": result.link,
        "conseil": result.text,
    }
