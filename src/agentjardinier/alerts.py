"""Pending Sollicitations: what Hermes should push now (issue #14).

Locked verdict (grilling 2026-11-19, traced on the issue):

- Families: climate states out of zone (the 4-state contract, untouched),
  care retards (arrosage/engrais via ``care``), global weather consignes
  (gel/canicule - NOT plant states, a distinct family; the closed state
  catalogue stays as is), and seasonal guidance (#26): open action windows,
  saison entries and per-species notes for the CURRENT inventory, one
  Sollicitation per (plante, fenetre, saison) - re-armed naturally each
  year by the year in the dedup key (verdict #26).
- Anti-spam: silence windows keyed by the dedup key ("plante, type" per
  PRD F10), durations as tested constants: states 72 h, retards 7 days
  (the weekly recap carries them anyway), weather consignes 24 h; guidance
  fires ONCE per key (no duration: the window stays "already told" until
  next year's key). This IS the anti-flapping mechanism (no hysteresis,
  locked in M1).
- Templates: deterministic French in ``ecrire-comme-arnaud`` style (short
  sentences, concrete figures, "=>" for the consequence, nominal care
  consignes, no dosage, no chemistry: S2 by construction). No LLM in the
  push path: an alert never waits for a free-tier quota. Every arrosage
  message carries the sensorial-signal caveat (verdict #26).
- The trigger tool records each push (``sollicitations_log``, append-only):
  the silence window starts there and M5 gets its journal material.
- The global weather consignes act on the CURRENT reading only. Outdoor
  plants (ADR 0014) also get forecast States (``outdoor``: gel_prevu,
  vent_fort, orage_grele), pushed as ``alerte_etat`` with their own dedup key
  per (plante, state).
- Sensitive plants for the frost consigne: groupes B/D (knowledge § 2.2,
  "froid du vitrage" hits their 16 deg C floor) plus species whose
  resolved cold floor is <= 12 deg C (Kalanchoe 10, plante Bastien 12,
  Croton 10, verdict #14 examples).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from agentjardinier.calendar import (
    SAISON_CROISSANCE,
    SAISON_REPOS,
    SAISON_TRANSITION,
    Calendar,
    Note,
    Window,
)
from agentjardinier.care import ARROSAGE, Retard, due_care
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.journal import avec_reference, is_actionable, reference
from agentjardinier.outdoor import (
    GEL_PREVU,
    ORAGE_GRELE,
    VENT_FORT,
    PrevisionEtat,
    forecast_states,
    pluie_repousse_arrosage,
    prevision_ids,
    prevision_labels,
)
from agentjardinier.rooms import (
    is_estimated,
    is_outdoor,
    latest_with_estimates,
    plant_row,
    room_label,
)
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

_WEATHER_ENTITY_ID = next(s.entity_id for s in SOURCES if s.kind == "weather")

MOIS_FR = {
    1: "janvier",
    2: "février",
    3: "mars",
    4: "avril",
    5: "mai",
    6: "juin",
    7: "juillet",
    8: "août",
    9: "septembre",
    10: "octobre",
    11: "novembre",
    12: "décembre",
}
SAISON_LABELS = {
    SAISON_CROISSANCE: "avril-septembre",
    SAISON_TRANSITION: "octobre",
    SAISON_REPOS: "novembre-mars",
}
_GUIDED_ACTIONS = ("rempotage", "taille", "bouturage")


def _mois_label(months: tuple[int, ...]) -> str:
    if len(months) == 12:
        return "toute l'année"
    if len(months) == 1:
        return MOIS_FR[months[0]]
    return f"{MOIS_FR[min(months)]}-{MOIS_FR[max(months)]}"


@dataclass(frozen=True)
class Sollicitation:
    """One ready-to-relay push: Hermes sends one message per Sollicitation."""

    type_: str  # alerte_etat | retard | consigne_meteo | guidance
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
    estimee: bool = False,
) -> str:
    releves = "estimés" if estimee else "relevés"
    parts = []
    for state_id in sorted(states):
        if state_id in (AIR_SEC, AIR_HUMIDE):
            seuil = resolved.air_sec if state_id == AIR_SEC else resolved.air_humide
            mesure = f"{_fr_number(humidity)} % HR {releves}, seuil {_fr_number(seuil)} %"
        else:
            seuil = resolved.froid if state_id == FROID else resolved.chaud
            mesure = f"{_fr_number(temperature)} °C {releves}, seuil {_fr_number(seuil)} °C"
        parts.append(
            f"{STATE_LABELS[state_id]} au {room_label} ({mesure})"
            f" => {STATE_CONSIGNES[state_id]}"
        )
    return f"{plant.nom} : " + " ; ".join(parts) + "."


def etat_sollicitations(
    inventory: Inventory,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]] | None,
) -> list[Sollicitation]:
    """Out-of-zone plants as ready-to-relay pushes (recap reuses it)."""
    if not latest:
        return []
    out: list[Sollicitation] = []
    for plant in inventory.plants:
        row = plant_row(latest, plant)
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
                    room_label(plant.piece),
                    room_states.states,
                    temperature,
                    humidity,
                    resolved,
                    is_estimated(plant.piece),
                ),
            )
        )
    return out


def _prevision_texte(plant: Plant, etat: PrevisionEtat) -> str | None:
    """One forecast State as a ready-to-relay line, None when nothing is asked.

    A plant left outside on purpose (``hivernage: dehors``) gets no frost push
    (the State stays visible on the fiche). The wording follows ``mode`` and
    ``hivernage``; no dosage, no chemistry.
    """
    en_pot = plant.mode == "pot"
    if etat.state_id == GEL_PREVU:
        if plant.hivernage == "dehors":
            return None
        mesure = (
            f"{_fr_number(etat.valeur)} °C prévus dans les prochaines heures,"
            f" seuil {_fr_number(etat.seuil)} °C"
        )
        if plant.hivernage == "rentrer" and plant.piece_hiver is not None:
            consigne = f"à rentrer en {room_label(plant.piece_hiver)} avant la nuit"
        elif plant.hivernage == "proteger" or not en_pot:
            consigne = "à protéger : voile d'hivernage, paillage au pied"
        else:
            consigne = "à rentrer ou à protéger (voile d'hivernage) avant la nuit"
        return f"{plant.nom} : gel prévu ({mesure}) => {consigne}."
    if etat.state_id == VENT_FORT:
        consigne = (
            "pot à l'abri du vent ou couché au sol"
            if en_pot
            else "tuteur et attaches à contrôler"
        )
        return (
            f"{plant.nom} : vent fort prévu ({_fr_number(etat.valeur)} km/h,"
            f" seuil {_fr_number(etat.seuil)} km/h) => {consigne}."
        )
    if etat.state_id == ORAGE_GRELE:
        consigne = (
            "pot mis à l'abri sous couvert" if en_pot else "voile de protection posé"
        )
        return f"{plant.nom} : orage ou grêle prévu => {consigne}."
    return None


def prevision_sollicitations(
    inventory: Inventory,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]] | None,
) -> list[Sollicitation]:
    """Forecast States of the outdoor plants as pushes (ADR 0014)."""
    if not latest:
        return []
    out: list[Sollicitation] = []
    for plant in inventory.plants:
        for etat in forecast_states(plant, inventory, latest, thresholds):
            texte = _prevision_texte(plant, etat)
            if texte is None:
                continue
            out.append(
                Sollicitation(
                    type_="alerte_etat",
                    plante=plant.nom,
                    cle=f"alerte_etat:{plant.id}:{etat.state_id}",
                    texte=texte,
                )
            )
    return out


def retard_texte(retard: Retard) -> str:
    """One overdue care as a ready-to-relay French line (recap reuses it)."""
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
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> list[Sollicitation]:
    out: list[Sollicitation] = []
    for plant in inventory.plants:
        # Rain, observed or forecast, postpones an outdoor plant's watering
        # retard (ADR 0014); nothing is declared.
        pluie = pluie_repousse_arrosage(plant, latest, thresholds, now) is not None
        due = due_care(
            plant, store.last_declaration_per_type(plant.nom), calendar, now, pluie
        )
        for retard in due.retards:
            out.append(
                Sollicitation(
                    type_="retard",
                    plante=plant.nom,
                    cle=f"retard:{plant.id}:{retard.type_}",
                    texte=retard_texte(retard),
                )
            )
    return out


def _plantes_sensibles(inventory: Inventory, thresholds: Thresholds) -> list[str]:
    """Groupes B/D + species with a resolved cold floor <= 12 deg C."""
    return [
        plant.nom
        for plant in inventory.plants
        if not is_outdoor(plant.piece)  # window frost does not touch a garden plant
        and (
            plant.groupe in ("B", "D")
            or inventory.resolved_thresholds(plant, thresholds).froid <= PLANCHER_SENSIBLE_C
        )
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
    if temperature < thresholds.meteo.gel:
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
    if temperature > thresholds.meteo.canicule:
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


def _fenetre_guidance(
    action: str, plant: Plant, window: Window, year: int
) -> Sollicitation:
    label = _mois_label(window.months_for(plant.espece))
    if action == "rempotage":
        texte = (
            f"{plant.nom} : fenêtre de rempotage ouverte ({label}) => si les"
            " racines débordent, rempotage au terreau frais ; sinon rien à faire."
        )
    elif action == "taille":
        texte = (
            f"{plant.nom} : fenêtre de taille ouverte ({label}) => taille"
            " structurante au démarrage de la croissance, cicatrisation rapide."
        )
    else:  # bouturage
        texte = (
            f"{plant.nom} : fenêtre de bouturage ouverte ({label}) => c'est le"
            " moment, enracinement rapide en pleine croissance."
        )
    return Sollicitation(
        type_="guidance",
        plante=plant.nom,
        cle=f"guidance:{plant.id}:{action}:{year}",
        texte=texte,
    )


def _engrais_guidance(plant: Plant, year: int) -> Sollicitation:
    return Sollicitation(
        type_="guidance",
        plante=plant.nom,
        cle=f"guidance:{plant.id}:engrais:{year}",
        texte=(
            f"{plant.nom} : fenêtre d'engrais ouverte (avril-septembre) =>"
            " apports dilués repris (famille C : 1 à 2 fois par an), arrêt en"
            " octobre."
        ),
    )


def _saison_guidance(
    plant: Plant, saison: str, frequence_jours: int, year: int
) -> Sollicitation:
    label = SAISON_LABELS[saison]
    if saison == SAISON_CROISSANCE:
        texte = (
            f"{plant.nom} : la croissance redémarre ({label}) => arrosage plus"
            f" fréquent (tous les {frequence_jours} jours pour le groupe"
            f" {plant.groupe}), apports dilués repris."
        )
    elif saison == SAISON_TRANSITION:
        texte = (
            f"{plant.nom} : la croissance ralentit ({label}) => arrosage espacé"
            f" (tous les {frequence_jours} jours), dernier apport d'engrais de"
            " la saison."
        )
    elif plant.groupe == "C":
        texte = (
            f"{plant.nom} : repos hivernal ({label}) => quasi-sec jusqu'en mars"
            f" (tous les {frequence_jours} jours au plus, terreau sec complet"
            " entre deux arrosages). " + SIGNAL_PRIME
        )
    elif plant.groupe == "B":
        texte = (
            f"{plant.nom} : repos hivernal ({label}) => arrosage réduit (tous"
            f" les {frequence_jours} jours) mais terreau jamais totalement sec."
        )
    else:
        texte = (
            f"{plant.nom} : repos hivernal ({label}) => arrosage espacé (tous"
            f" les {frequence_jours} jours), plus d'engrais avant le printemps."
        )
    return Sollicitation(
        type_="guidance",
        plante=plant.nom,
        cle=f"guidance:{plant.id}:saison:{saison}:{year}",
        texte=texte,
    )


def open_windows(
    plant: Plant, calendar: Calendar, month: int
) -> list[tuple[str, Window]]:
    """The guided action windows open for this plant's species this month."""
    windows = [(action, calendar.window_for(action, plant)) for action in _GUIDED_ACTIONS]
    return [(action, window) for action, window in windows if window.is_open(plant.espece, month)]


def open_note(plant: Plant, calendar: Calendar, month: int) -> Note | None:
    """The species' seasonal note if its window holds this month, else None."""
    note = calendar.note_for(plant)
    if note is not None and month in note.fenetre:
        return note
    return None


def guidance_sollicitations(
    inventory: Inventory, calendar: Calendar, now: datetime
) -> list[Sollicitation]:
    """Open windows x the CURRENT inventory, one Sollicitation per key.

    Semantics locked in verdict #26: the opening is observed at the first
    cycle where the window is open without a journaled Sollicitation for
    (plante, fenetre, saison) - the year in the key re-arms next year.
    Never a species outside the inventory (rule #9): the loop runs over
    ``inventory.plants`` only.
    """
    month, year = now.month, now.year
    saison = calendar.saison_for(month)
    out: list[Sollicitation] = []
    for plant in inventory.plants:
        if plant.a_documenter or plant.groupe is None:
            continue  # an Ébauche gets no species-level guidance (ADR 0008)
        for action, window in open_windows(plant, calendar, month):
            out.append(_fenetre_guidance(action, plant, window, year))
        if calendar.engrais_ouvert(month, plant):
            out.append(_engrais_guidance(plant, year))
        frequence = calendar.arrosage_jours(plant.groupe, month)
        out.append(_saison_guidance(plant, saison, frequence, year))
        note = open_note(plant, calendar, month)
        if note is not None:
            out.append(
                Sollicitation(
                    type_="guidance",
                    plante=plant.nom,
                    cle=f"guidance:{plant.id}:note:{year}",
                    texte=f"{plant.nom} : {note.texte}.",
                )
            )
    return out


def pending_sollicitations(
    inventory: Inventory,
    thresholds: Thresholds,
    calendar: Calendar,
    store: Any,
    now: datetime,
) -> list[Sollicitation]:
    """Everything due by content: states, retards, weather, guidance.

    Silence windows are NOT applied here: that is the trigger side
    (``pending_payload``), so a future consultation surface can list the
    full dues without consuming silences.
    """
    latest = latest_with_estimates(store.latest_per_entity())
    if not latest:
        return []
    out = etat_sollicitations(inventory, thresholds, latest)
    out += prevision_sollicitations(inventory, thresholds, latest)
    out += _retard_sollicitations(inventory, calendar, store, now, thresholds, latest)
    meteo = _meteo_sollicitation(inventory, thresholds, latest)
    if meteo is not None:
        out.append(meteo)
    out += guidance_sollicitations(inventory, calendar, now)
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


def alerts_payload(store, inventory, thresholds) -> dict:
    """Plants with at least one active state - a consultation, not pushes."""
    latest = latest_with_estimates(store.latest_per_entity())
    if not latest:
        return {"erreur": "aucun snapshot disponible"}
    plantes = []
    for plant in inventory.plants:
        row = plant_row(latest, plant)
        if row is None:
            continue
        horodatage, raw_state, attributes = row
        temperature, humidity = measures_from_attributes(raw_state, attributes)
        resolved = inventory.resolved_thresholds(plant, thresholds)
        room_states = compute_room_states(
            plant.piece, plant.nom, horodatage, temperature, humidity, resolved
        )
        previsions = forecast_states(plant, inventory, latest, thresholds)
        if not room_states.states and not previsions:
            continue
        plantes.append(
            {
                "id": plant.id,
                "nom": plant.nom,
                "espece": plant.espece,
                "piece": plant.piece,
                "etats": {
                    "ids": sorted(room_states.states) + prevision_ids(previsions),
                    "labels": [
                        STATE_LABELS[state_id] for state_id in sorted(room_states.states)
                    ]
                    + prevision_labels(previsions),
                },
            }
        )
    return {
        "plantes": plantes,
        "note": "consultation ; les alertes poussées passent par get_pending_alerts (#14)",
    }


def meteo_payload(
    inventory: Inventory,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]] | None,
) -> dict[str, Any]:
    """The weather consigne as structured data for the UI badges (M3, Q4).

    Pure: reuses the exact consigne logic (gel/canicule thresholds) and
    returns the family id (``gel``/``canicule``/None) with the reading -
    never the French text as data. No measure invents nothing.
    """
    consigne = (
        _meteo_sollicitation(inventory, thresholds, latest)
        if latest
        else None
    )
    row = latest.get(_WEATHER_ENTITY_ID) if latest else None
    horodatage = row[0] if row is not None else None
    temperature: Any = None
    if row is not None:
        value = row[2].get("temperature")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            temperature = float(value)
    type_: str | None = None
    if consigne is not None:
        type_ = consigne.cle.split(":")[1]  # consigne_meteo:gel|canicule
    return {"type": type_, "temperature": temperature, "last_snapshot": horodatage}


def record_sollicitations(
    store: Any, sollicitations: list[Sollicitation], now: datetime
) -> list[int]:
    """Append each push to ``sollicitations_log``; no deletion, ever.

    Returns the journal ids, in order: the references Hermes relays.
    """
    return [
        store.create_sollicitation(
            type_=sollicitation.type_,
            plante=sollicitation.plante,
            cle=sollicitation.cle,
            texte=sollicitation.texte,
            envoyee_le=now.isoformat(),
            actionnable=is_actionable(sollicitation.type_),
        )
        for sollicitation in sollicitations
    ]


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
    Guidance keys are "already told" forever (no duration, verdict #26).
    """
    dues = []
    for s in pending_sollicitations(inventory, thresholds, calendar, store, now):
        if s.type_ == "guidance":
            already_sent = store.last_sollicitation_by_key(s.cle) is not None
            if not already_sent:
                dues.append(s)
        elif not in_silence(store, s, now):
            dues.append(s)
    ids = record_sollicitations(store, dues, now)
    return {
        "genere_le": now.isoformat(),
        "sollicitations": [
            {
                "type": s.type_,
                "plante": s.plante,
                "ref": reference("sollicitation", sid),
                "texte": avec_reference(s.texte, "sollicitation", sid),
            }
            for s, sid in zip(dues, ids, strict=True)
        ],
        "note": (
            "relaye chaque Sollicitation telle quelle :"
            " un message par Sollicitation, jamais fusionnées ni résumées"
        ),
    }
