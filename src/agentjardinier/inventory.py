"""Inventory: the truth about the followed plants (issue #9, ADR 0007).

- ``config/inventory.yaml`` lives in the repo (git canonique) and is
  mounted into the container - writable since M3 (grilling Q1, 2026-11-20):
  the UI writes it in volume and the service reloads in memory.
- Loaded once at startup, then reloaded ONLY through the validated write
  path (``inventory_writer``). Missing or invalid file = clear boot
  failure.
- Structural validation only: the inventory is self-carried (ADR 0007) and is
  NEVER validated against ``docs/knowledge/`` at boot - that link is a repo
  surface (``agentjardinier.knowledge`` + coverage test), not a runtime one.
- Overrides of the Fiche espèce (ADR 0008, issue #21): a plant keeps its
  identity and only what differs from its species fiche. ``raw_plants`` are
  what the YAML holds (written back as is); ``plants`` are the effective
  plants every reader sees. Precedence, key by key: plant > fiche > room >
  defaults (the M1 rule, issue #6, with the fiche inserted). A plant whose
  species has no fiche is an Ébauche (``a_documenter``): room thresholds,
  no species-level description.
- Declaration canonicalization (verdict #9): an exact case-insensitive match
  on ``nom`` resolves to the canonical name; anything else is stored as
  declared, and a plant outside the inventory never enters a Conseil
  (guaranteed structurally by the advice pipeline, PRD F4).
"""

import re
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from agentjardinier.rooms import is_outdoor, known_room_ids, zone_by_id
from agentjardinier.species import FicheEspece, Guidance, rattacher
from agentjardinier.thresholds import RoomThresholds, Thresholds

DEFAULT_INVENTORY_PATH = Path("config/inventory.yaml")

_REQUIREMENT_KEYS = ("air_sec", "air_humide", "froid", "chaud")
_REQUIRED_FIELDS = ("id", "nom", "espece", "piece")
# Descriptive fields and thresholds are overrides of the Fiche espèce since
# ADR 0008: absent = taken from the fiche.
_DESCRIPTIVE_FIELDS = ("lumiere", "groupe", "arrosage", "saisonnalite")
_OPTIONAL_FIELDS = (
    "exigences",
    *_DESCRIPTIVE_FIELDS,
    "pot",
    "note",
    "a_documenter",
    "emplacement",
    "pot_matiere",
    "date_acquisition",
    "substrat",
    "humidite_cible",
    "zone",
    "mode",
    "hivernage",
    "piece_hiver",
    "arrosage_exterieur",
    "fragile_vent",
    "position",
)
# Identity fields added by the DA-redesign grilling (Q13, 2026-11-22): all
# optional, all descriptive, none read by a rule (the État computation is
# untouched). ``pot_matiere`` is a closed vocabulary; the UI shows the
# French labels, the YAML stores the slug.
_POT_MATIERES = ("terracotta", "ceramique", "plastique", "reserve_eau")
# Outdoor fields (ADR 0014, M6): all optional, only meaningful for a plant of
# an outdoor room. ``zone`` is required there; ``hivernage``/``piece_hiver``
# drive the frost advice, ``fragile_vent`` opts the plant in to wind/storm
# alerts. None is read by the climate rules.
_MODES = ("pot", "pleine_terre")
_HIVERNAGES = ("rentrer", "proteger", "dehors")


@dataclass(frozen=True)
class PlantRequirements:
    """Partial per-plant thresholds; ``None`` inherits the room resolution."""

    air_sec: float | None = None
    air_humide: float | None = None
    froid: float | None = None
    chaud: float | None = None


@dataclass(frozen=True)
class Plant:
    """One followed plant; descriptive fields feed the LLM, never rules."""

    id: str
    nom: str
    espece: str
    piece: str
    exigences: PlantRequirements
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
    zone: str | None = None
    mode: str | None = None
    hivernage: str | None = None
    piece_hiver: str | None = None
    arrosage_exterieur: str | None = None
    fragile_vent: bool = False
    # ADR 0017: where the plant sits on its plan, % of the plan's width and
    # height (display only, never read by a rule); None = still to place.
    position: tuple[float, float] | None = None
    a_documenter: bool = False
    # From the species fiche only (ADR 0009): calendar windows and guidance
    # that override config/calendar.yaml; never written to the YAML.
    fenetres: dict[str, tuple[int, ...]] = field(default_factory=dict, hash=False)
    guidance: Guidance | None = None


class Inventory:
    """The followed plants: raw overrides as written, effective plants as read.

    ``fiches`` is the agent's memory (latest revision per species, ADR 0008);
    an empty memory leaves every plant as written.
    """

    def __init__(self, plants: list[Plant], fiches: list[FicheEspece] | tuple = ()) -> None:
        self.raw_plants = plants
        self.fiches = list(fiches)
        self._fiche_by_id: dict[str, FicheEspece | None] = {
            plant.id: rattacher(plant.espece, self.fiches) for plant in plants
        }
        self._raw_by_id: dict[str, Plant] = {plant.id: plant for plant in plants}
        self.plants = [self._effective(plant) for plant in plants]
        self.by_id: dict[str, Plant] = {plant.id: plant for plant in self.plants}
        self.by_nom: dict[str, Plant] = {
            plant.nom.casefold(): plant for plant in self.plants
        }

    def _effective(self, plant: Plant) -> Plant:
        fiche = self._fiche_by_id[plant.id]
        if fiche is None:
            # No fiche: an Ébauche when the memory is loaded; with an empty
            # memory (tests, boot before the store) the plant stays as written.
            return replace(plant, a_documenter=plant.a_documenter or bool(self.fiches))
        own = plant.exigences
        merged = {
            key: getattr(own, key) if getattr(own, key) is not None else fiche.exigences.get(key)
            for key in _REQUIREMENT_KEYS
        }
        return replace(
            plant,
            lumiere=plant.lumiere or fiche.lumiere,
            groupe=plant.groupe or fiche.groupe,
            arrosage=plant.arrosage or fiche.arrosage,
            saisonnalite=plant.saisonnalite or fiche.saisonnalite,
            exigences=PlantRequirements(**merged),
            a_documenter=False,
            fenetres=dict(fiche.fenetres),
            guidance=fiche.guidance,
        )

    def with_plants(self, plants: list[Plant]) -> "Inventory":
        """Same memory, new raw plants (the UI write path)."""
        return Inventory(plants, self.fiches)

    def fiche_of(self, plant_id: str) -> FicheEspece | None:
        return self._fiche_by_id.get(plant_id)

    def get(self, plant_id: str) -> Plant | None:
        return self.by_id.get(plant_id)

    def find(self, plant_key: str) -> Plant | None:
        """A plant by exact ``id`` or canonical ``nom``, case-insensitively.

        The MCP tools take "un nom/id de cette liste" (get_advice,
        poser_question): callers pass the canonical noms the descriptions
        list - ``Arum Jaune`` - or the stable id. The nom is the canonical
        key of Déclarations and Conseils (verdict #9): a renamed plant
        keeps its id, its nom must still resolve.
        """
        return self.by_id.get(plant_key) or self.by_nom.get(
            plant_key.strip().casefold()
        )

    def resolved_thresholds(
        self, plant: Plant, thresholds: Thresholds
    ) -> RoomThresholds:
        """Plant > fiche > room > defaults, key by key (M1 #6 + ADR 0008).

        ``plant`` is an effective plant: its exigences already merge the
        plant's overrides over its fiche.
        """
        base = thresholds.for_entity(plant.piece)
        req = plant.exigences
        return RoomThresholds(
            air_sec=base.air_sec if req.air_sec is None else req.air_sec,
            air_humide=base.air_humide if req.air_humide is None else req.air_humide,
            froid=base.froid if req.froid is None else req.froid,
            chaud=base.chaud if req.chaud is None else req.chaud,
        )

    def threshold_source(self, plant_id: str, key: str, thresholds: Thresholds) -> str:
        """Where a threshold comes from: plante, espece, piece or defaut."""
        raw = self._raw_by_id[plant_id]
        if getattr(raw.exigences, key) is not None:
            return "plante"
        fiche = self._fiche_by_id[plant_id]
        if fiche is not None and key in fiche.exigences:
            return "espece"
        return "piece" if raw.piece in thresholds.overrides else "defaut"

    def resolve_nom(self, label: str) -> str:
        """Canonical ``nom`` on exact case-insensitive match, else as declared.

        Tolerant by design (verdict #9): the stored label stays a free-form
        truth of what was declared; only an unambiguous match canonicalizes.
        The match is on the ``nom`` first, then on the ``id``: the UI posts
        the plant id, and an id that differs from the nom (``plante_bastien``
        vs ``plante Bastien``) must still land on the canonical key.
        """
        key = label.strip().casefold()
        plant = self.by_nom.get(key) or self.by_id.get(key)
        return plant.nom if plant is not None else label


def overrides_only(plant: Plant, fiche: FicheEspece | None) -> Plant:
    """What the YAML keeps for a plant: only its écarts to the fiche (ADR 0008).

    No fiche: everything typed is kept and the plant is marked an Ébauche.
    """
    if fiche is None:
        return replace(plant, a_documenter=True)
    own = plant.exigences
    kept = {
        key: None if getattr(own, key) == fiche.exigences.get(key) else getattr(own, key)
        for key in _REQUIREMENT_KEYS
    }
    return replace(
        plant,
        lumiere=None if plant.lumiere == fiche.lumiere else plant.lumiere,
        groupe=None if plant.groupe == fiche.groupe else plant.groupe,
        arrosage=None if plant.arrosage == fiche.arrosage else plant.arrosage,
        saisonnalite=None if plant.saisonnalite == fiche.saisonnalite else plant.saisonnalite,
        exigences=PlantRequirements(**kept),
        a_documenter=False,
    )


def _text(raw: dict[str, Any], key: str, context: str) -> str:
    value = raw.get(key)
    if value is None:
        raise ValueError(f"{context}: missing field '{key}'")
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: '{key}' must be a non-empty string")
    return value.strip()


def _optional_text(raw: dict[str, Any], key: str, context: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: '{key}' must be a non-empty string")
    return value.strip()


def _optional_date(raw: dict[str, Any], key: str, context: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(
            f"{context}: '{key}' must be an ISO date string (YYYY-MM-DD)"
        )
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"{context}: '{key}' must be an ISO date (YYYY-MM-DD), got {value!r}"
        ) from exc
    return value


def _requirement(values: Any, context: str) -> PlantRequirements:
    if not isinstance(values, dict):
        raise ValueError(f"{context} must be a mapping")
    unknown = set(values) - set(_REQUIREMENT_KEYS)
    if unknown:
        raise ValueError(
            f"{context}: unknown keys {sorted(unknown)} - the contract keys "
            f"are {list(_REQUIREMENT_KEYS)}"
        )
    numbers: dict[str, float] = {}
    for key in _REQUIREMENT_KEYS:
        value = values.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{context}.{key} must be a number, got {value!r}")
        numbers[key] = float(value)
    if (
        numbers.get("air_sec") is not None
        and numbers.get("air_humide") is not None
        and numbers["air_sec"] >= numbers["air_humide"]
    ):
        raise ValueError(f"{context}: air_sec must be below air_humide")
    if (
        numbers.get("froid") is not None
        and numbers.get("chaud") is not None
        and numbers["froid"] >= numbers["chaud"]
    ):
        raise ValueError(f"{context}: froid must be below chaud")
    return PlantRequirements(**numbers)


def _position(raw: Any, context: str) -> tuple[float, float] | None:
    """``position: {x, y}`` in percent of the plan (ADR 0017), or None."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {"x", "y"}:
        raise ValueError(f"{context}: 'position' must be a mapping with 'x' and 'y'")
    values = []
    for axis in ("x", "y"):
        value = raw[axis]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{context}: position.{axis} must be a number, got {value!r}")
        if not 0 <= value <= 100:
            raise ValueError(f"{context}: position.{axis} must be within [0, 100]")
        values.append(float(value))
    return values[0], values[1]


def _outdoor_fields(
    raw: dict[str, Any], piece: str, context: str
) -> tuple[str | None, str | None, str | None, str | None, bool]:
    """Validate zone/mode/hivernage/piece_hiver/fragile_vent against the room.

    An outdoor room needs a ``zone`` of that room; an indoor plant has no
    ``zone`` (a plant brought in loses it). ``mode``, ``hivernage``,
    ``piece_hiver`` and ``fragile_vent`` are the plant's own and survive a
    winter indoors (``movement``, ADR 0014).
    """
    zone = _optional_text(raw, "zone", context)
    mode = raw.get("mode")
    hivernage = raw.get("hivernage")
    piece_hiver = _optional_text(raw, "piece_hiver", context)
    fragile_vent = raw.get("fragile_vent", False)
    if not isinstance(fragile_vent, bool):
        raise ValueError(f"{context}: 'fragile_vent' must be a boolean")
    if mode is not None and mode not in _MODES:
        raise ValueError(f"{context}: mode must be one of {list(_MODES)}, got {mode!r}")
    if hivernage is not None and hivernage not in _HIVERNAGES:
        raise ValueError(
            f"{context}: hivernage must be one of {list(_HIVERNAGES)}, got {hivernage!r}"
        )
    if is_outdoor(piece):
        found = zone_by_id(zone)
        if zone is None:
            raise ValueError(f"{context}: a plant of an outdoor room needs a 'zone'")
        if found is None or found[0].id != piece:
            raise ValueError(
                f"{context}: unknown zone {zone!r} for the outdoor room {piece!r}"
            )
    elif zone is not None:
        raise ValueError(
            f"{context}: 'zone' only applies to a plant of an outdoor room, "
            f"not of {piece!r}"
        )
    if hivernage == "rentrer":
        if piece_hiver is None:
            raise ValueError(f"{context}: hivernage 'rentrer' needs a 'piece_hiver'")
    elif piece_hiver is not None:
        raise ValueError(f"{context}: 'piece_hiver' only goes with hivernage 'rentrer'")
    if piece_hiver is not None and (
        piece_hiver not in known_room_ids() or is_outdoor(piece_hiver)
    ):
        raise ValueError(
            f"{context}: piece_hiver {piece_hiver!r} must be an indoor room "
            f"({sorted(r for r in known_room_ids() if not is_outdoor(r))})"
        )
    return zone, mode, hivernage, piece_hiver, fragile_vent


def plant_from_raw(raw: Any, index: int) -> Plant:
    """Validate one raw plant mapping into a Plant; ValueError on any fault.

    Public since M3: the UI write endpoints (F13) reuse the exact same
    validation as the YAML load - one contract, one implementation.
    """
    context = f"plants[{index}]"
    if not isinstance(raw, dict):
        raise ValueError(f"{context} must be a mapping")
    unknown = set(raw) - set(_REQUIRED_FIELDS) - set(_OPTIONAL_FIELDS)
    if unknown:
        raise ValueError(f"{context}: unknown fields {sorted(unknown)}")

    plant_id = _text(raw, "id", context)
    if re.fullmatch(r"[a-z0-9_]+", plant_id) is None:
        raise ValueError(
            f"{context}: 'id' must be a snake_case slug (lowercase letters, "
            f"digits, underscores), got {plant_id!r}"
        )
    nom = _text(raw, "nom", context)
    espece = _text(raw, "espece", context)
    piece = _text(raw, "piece", context)
    if piece not in known_room_ids():
        raise ValueError(
            f"{context}: unknown piece {piece!r}: a piece is a measured climate "
            f"entity_id from SPEC.md or a room of config/rooms.yaml "
            f"({sorted(known_room_ids())})"
        )
    exigences = _requirement(raw.get("exigences") or {}, f"{context}.exigences")

    a_documenter = raw.get("a_documenter", False)
    if not isinstance(a_documenter, bool):
        raise ValueError(f"{context}: 'a_documenter' must be a boolean")

    pot_matiere = raw.get("pot_matiere")
    if pot_matiere is not None and pot_matiere not in _POT_MATIERES:
        raise ValueError(
            f"{context}: pot_matiere must be one of {list(_POT_MATIERES)}, "
            f"got {pot_matiere!r}"
        )
    humidite_cible = raw.get("humidite_cible")
    if humidite_cible is not None:
        if isinstance(humidite_cible, bool) or not isinstance(
            humidite_cible, (int, float)
        ):
            raise ValueError(
                f"{context}: humidite_cible must be a number, got {humidite_cible!r}"
            )
        humidite_cible = float(humidite_cible)
        if not 0 < humidite_cible <= 100:
            raise ValueError(
                f"{context}: humidite_cible must be within (0, 100], "
                f"got {humidite_cible!r}"
            )

    zone, mode, hivernage, piece_hiver, fragile_vent = _outdoor_fields(
        raw, piece, context
    )

    position = _position(raw.get("position"), context)

    return Plant(
        id=plant_id,
        nom=nom,
        espece=espece,
        piece=piece,
        exigences=exigences,
        lumiere=_optional_text(raw, "lumiere", context),
        groupe=_optional_text(raw, "groupe", context),
        arrosage=_optional_text(raw, "arrosage", context),
        saisonnalite=_optional_text(raw, "saisonnalite", context),
        pot=_optional_text(raw, "pot", context),
        note=_optional_text(raw, "note", context),
        emplacement=_optional_text(raw, "emplacement", context),
        pot_matiere=pot_matiere,
        date_acquisition=_optional_date(raw, "date_acquisition", context),
        substrat=_optional_text(raw, "substrat", context),
        humidite_cible=humidite_cible,
        zone=zone,
        mode=mode,
        hivernage=hivernage,
        piece_hiver=piece_hiver,
        arrosage_exterieur=_optional_text(raw, "arrosage_exterieur", context),
        fragile_vent=fragile_vent,
        position=position,
        a_documenter=a_documenter,
    )


def inventory_from_yaml(text: str) -> Inventory:
    """Parse and validate inventory YAML text; ValueError on any fault.

    Text-in, Inventory-out: the load path (file + SystemExit wrap) and the
    UI write path (candidate validation BEFORE any disk change, grilling
    Q1 2026-11-20) share this single implementation.
    """
    raw = yaml.safe_load(text)
    if not isinstance(raw, dict):
        raise ValueError("inventory must contain a mapping")

    plants_raw = raw.get("plants")
    if not isinstance(plants_raw, list):
        raise ValueError("a 'plants' list is required")
    if not plants_raw:
        raise ValueError("'plants' must contain at least one plant")
    plants = [plant_from_raw(item, index) for index, item in enumerate(plants_raw)]

    seen_ids: set[str] = set()
    seen_noms: set[str] = set()
    for plant in plants:
        if plant.id in seen_ids:
            raise ValueError(f"duplicate plant id '{plant.id}'")
        seen_ids.add(plant.id)
        nom_key = plant.nom.casefold()
        if nom_key in seen_noms:
            raise ValueError(f"duplicate plant nom '{plant.nom}' (case-insensitive)")
        seen_noms.add(nom_key)
    return Inventory(plants)


def load_inventory(path: Path = DEFAULT_INVENTORY_PATH) -> Inventory:
    """Load and validate the inventory file; SystemExit with a clear message.

    Same spirit as ``load_thresholds``: data-only, read once at startup,
    loud failures. Runtime reloads happen through the UI write path
    (grilling Q1 2026-11-20): every write revalidates and swaps the live
    object - no restart anymore, no silent reload either.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SystemExit(
            f"Inventory file not found: {path} - the inventory is data "
            "(ADR 0007), the service refuses to start without it."
        ) from exc
    try:
        return inventory_from_yaml(text)
    except yaml.YAMLError as exc:
        raise SystemExit(f"Inventory file {path} is not valid YAML: {exc}") from exc
    except ValueError as exc:
        raise SystemExit(f"Inventory file {path} is invalid: {exc}") from exc
