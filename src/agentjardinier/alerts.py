"""Pending Sollicitations: what Hermes should push now (issue #14).

Locked verdict (grilling 2026-11-19, traced on the issue):

- Families in this PR: climate states out of zone (the 4-state contract,
  untouched), care retards (arrosage/engrais via ``care``), global weather
  consignes (gel/canicule). Weather consignes are NOT plant states: they
  are a distinct family, the closed state catalogue stays as is (M1
  arbitrage 2 on #6 re-evaluated here). Seasonal guidance joins in #26.
- Anti-spam: silence windows keyed by the dedup key ("plante, type" per
  PRD F10), durations as tested constants: states 72 h, retards 7 days
  (the weekly recap carries them anyway), weather consignes 24 h. This IS
  the anti-flapping mechanism (no hysteresis, locked in M1).
- Templates: deterministic French in ``ecrire-comme-arnaud`` style (short
  sentences, concrete figures, "=>" for the consequence, nominal care
  consignes, no dosage, no chemistry: S2 by construction). No LLM in the
  push path: an alert never waits for a free-tier quota. Every arrosage
  message carries the sensorial-signal caveat (verdict #26).
- The trigger tool records each push (``sollicitations_log``, append-only):
  the silence window starts there and M5 gets its journal material.
- Weather thresholds act on the CURRENT reading only; forecasts are out of
  reach in read-only mode anyway (ADR 0005: no get_forecasts service call).
- Sensitive plants for the frost consigne: groupes B/D (knowledge § 2.2,
  "froid du vitrage" hits their 16 deg C floor) plus species whose
  resolved cold floor is <= 12 deg C (Kalanchoe 10, plante Bastien 12,
  Croton 10, verdict #14 examples).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from agentjardinier.calendar import Calendar
from agentjardinier.care import ARROSAGE, Retard, due_care
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.rules import (
    AIR_HUMIDE,
    AIR_SEC,
    CHAUD,
    FROID,
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.sources import SOURCES
from agentjardinier.thresholds import Thresholds

GEL_SEUIL_C = 0.0
CANICULE_SEUIL_C = 32.0
PLANCHER_SENSIBLE_C = 12.0

# Silence windows in hours, by Sollicitation type (verdict #14).
SILENCE_HOURS = {
    "alerte_etat": 72,
    "retard": 168,
    "consigne_meteo": 24,
}

# Nominal care consignes (ecrire-comme-arnaud): gender-free, one per state
# id. Sourced from the knowledge doc § 2.2 levers (radiators, pebble trays,
# window cold) - no dosage, no chemistry.
STATE_CONSIGNES = {
    AIR_SEC: "coupelle de galets ou brumisation, et à distance du radiateur",
    AIR_HUMIDE: "aération de la pièce, éloignement de la source d'humidité",
    FROID: "éloignement du vitrage (20-30 cm) ou voilage, hors courant d'air",
    CHAUD: "ombrage du vitrage et éloignement de la source de chaleur",
}

SIGNAL_PRIME = "Le signal prime : terreau sec avant d'arroser."

_ROOM_LABELS = {s.entity_id: s.label for s in SOURCES if s.kind == "climate"}
_WEATHER_ENTITY_ID = next(s.entity_id for s in SOURCES if s.kind == "weather")


@dataclass(frozen=True)
class Sollicitation:
    """One ready-to-relay push: Hermes sends one message per Sollicitation."""

    type_: str  # alerte_etat | retard | consigne_meteo (guidance joins in #26)
    plante: str | None  # canonical nom; None for global consignes
    cle: str  # dedup key: the silence window anchors here
    texte: str


def _fr_number(value: float) -> str:
    """French decimal display: 35 not 35.0, -2.4 -> "-2,4"."""
    return f"{value:g}".replace(".", ",")


def _etat_texte(
    plant: Plant,
    room_label: str,
    states: frozenset[str],
    temperature: float | None,
    humidity: float | None,
    resolved: Any,
) -> str:
    parts = []
    for state_id in sorted(states):
        if state_id in (AIR_SEC, AIR_HUMIDE):
            seuil = resolved.air_sec if state_id == AIR_SEC else resolved.air_humide
            mesure = f"{_fr_number(humidity)} % HR relevés, seuil {_fr_number(seuil)} %"
        else:
            seuil = resolved.froid if state_id == FROID else resolved.chaud
            mesure = f"{_fr_number(temperature)} °C relevés, seuil {_fr_number(seuil)} °C"
        parts.append(
            f"{STATE_LABELS[state_id]} au {room_label} ({mesure})"
            f" => {STATE_CONSIGNES[state_id]}"
        )
    return f"{plant.nom} : " + " ; ".join(parts) + "."


def _etat_sollicitations(
    inventory: Inventory,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> list[Sollicitation]:
    out: list[Sollicitation] = []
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
        out.append(
            Sollicitation(
                type_="alerte_etat",
                plante=plant.nom,
                cle=f"alerte_etat:{plant.id}",
                texte=_etat_texte(
                    plant,
                    _ROOM_LABELS.get(plant.piece, plant.piece),
                    room_states.states,
                    temperature,
                    humidity,
                    resolved,
                ),
            )
        )
    return out


def _retard_texte(retard: Retard) -> str:
    if retard.type_ == ARROSAGE:
        return (
            f"{retard.plant.nom} : arrosage en retard ({retard.jours} jours depuis"
            f" la dernière Déclaration ; rythme {retard.saison} du groupe"
            f" {retard.plant.groupe} : tous les {retard.frequence_jours} jours)"
            " => arrosage à fond puis soucoupe vidée. " + SIGNAL_PRIME
        )
    return (
        f"{retard.plant.nom} : engrais en retard ({retard.jours} jours depuis la"
        f" dernière Déclaration ; groupe {retard.plant.groupe} : tous les"
        f" {retard.frequence_jours} jours en fenêtre) => apport dilué au prochain"
        " arrosage, jamais de surdosage."
    )


def _retard_sollicitations(
    inventory: Inventory,
    calendar: Calendar,
    store: Any,
    now: datetime,
) -> list[Sollicitation]:
    out: list[Sollicitation] = []
    for plant in inventory.plants:
        due = due_care(plant, store.last_declaration_per_type(plant.nom), calendar, now)
        for retard in due.retards:
            out.append(
                Sollicitation(
                    type_="retard",
                    plante=plant.nom,
                    cle=f"retard:{plant.id}:{retard.type_}",
                    texte=_retard_texte(retard),
                )
            )
    return out


def _plantes_sensibles(inventory: Inventory, thresholds: Thresholds) -> list[str]:
    """Groupes B/D + species with a resolved cold floor <= 12 deg C."""
    return [
        plant.nom
        for plant in inventory.plants
        if plant.groupe in ("B", "D")
        or inventory.resolved_thresholds(plant, thresholds).froid <= PLANCHER_SENSIBLE_C
    ]


def _meteo_sollicitation(
    inventory: Inventory,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> Sollicitation | None:
    row = latest.get(_WEATHER_ENTITY_ID)
    if row is None:
        return None
    _horodatage, raw_state, attributes = row
    temperature = attributes.get("temperature")
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
        return None  # no measure, no invented consigne (SPEC fait loi)
    if temperature < GEL_SEUIL_C:
        sensibles = _plantes_sensibles(inventory, thresholds)
        noms = f" Plantes sensibles au froid du vitrage : {', '.join(sensibles)}." if sensibles else ""
        return Sollicitation(
            type_="consigne_meteo",
            plante=None,
            cle="consigne_meteo:gel",
            texte=(
                f"Gel dehors ({_fr_number(temperature)} °C relevés à la météo)."
                f"{noms} => éloignement de 20-30 cm de la fenêtre ou voilage"
                " interposé ce soir."
            ),
        )
    if temperature > CANICULE_SEUIL_C:
        return Sollicitation(
            type_="consigne_meteo",
            plante=None,
            cle="consigne_meteo:canicule",
            texte=(
                f"Canicule ({_fr_number(temperature)} °C relevés à la météo)."
                " => ombrage du vitrage, plantes éloignées de la fenêtre, et"
                f" surveillance du dessèchement. {SIGNAL_PRIME}"
            ),
        )
    return None


def pending_sollicitations(
    inventory: Inventory,
    thresholds: Thresholds,
    calendar: Calendar,
    store: Any,
    now: datetime,
) -> list[Sollicitation]:
    """Everything due by content: states, retards, weather consigne.

    Silence windows are NOT applied here: that is the trigger side
    (``pending_payload``), so a future consultation surface can list the
    full dues without consuming silences.
    """
    latest = store.latest_per_entity()
    if not latest:
        return []
    out = _etat_sollicitations(inventory, thresholds, latest)
    out += _retard_sollicitations(inventory, calendar, store, now)
    meteo = _meteo_sollicitation(inventory, thresholds, latest)
    if meteo is not None:
        out.append(meteo)
    return out


def in_silence(store: Any, sollicitation: Sollicitation, now: datetime) -> bool:
    """True while the dedup key's silence window (verdict durations) runs."""
    sent = store.last_sollicitation_by_key(sollicitation.cle)
    if sent is None:
        return False
    parsed = datetime.fromisoformat(sent)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return (now - parsed) < timedelta(hours=SILENCE_HOURS[sollicitation.type_])


def record_sollicitations(store: Any, sollicitations: list[Sollicitation], now: datetime) -> None:
    """Append each push to ``sollicitations_log``; no deletion, ever."""
    for sollicitation in sollicitations:
        store.create_sollicitation(
            type_=sollicitation.type_,
            plante=sollicitation.plante,
            cle=sollicitation.cle,
            texte=sollicitation.texte,
            envoyee_le=now.isoformat(),
        )


def pending_payload(
    inventory: Inventory,
    thresholds: Thresholds,
    calendar: Calendar,
    store: Any,
    now: datetime,
) -> dict[str, Any]:
    """The trigger surface (tool ``get_pending_alerts``): dues minus silence.

    Side effect by design (verdict #14): every returned Sollicitation is
    journaled, which starts its silence window. One call per polling cycle.
    """
    dues = [
        s for s in pending_sollicitations(inventory, thresholds, calendar, store, now)
        if not in_silence(store, s, now)
    ]
    record_sollicitations(store, dues, now)
    return {
        "genere_le": now.isoformat(),
        "sollicitations": [
            {"type": s.type_, "plante": s.plante, "texte": s.texte} for s in dues
        ],
        "note": (
            "relaye chaque Sollicitation telle quelle :"
            " un message par Sollicitation, jamais fusionnées ni résumées"
        ),
    }
