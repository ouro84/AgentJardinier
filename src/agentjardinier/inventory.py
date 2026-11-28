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
- Threshold precedence (locked M1, issue #6): species > room > defaults,
  key by key over the four contract keys. Partial overrides inherit the room
  resolution; the rules themselves are untouched (ADR 0002 contract).
- Declaration canonicalization (verdict #9): an exact case-insensitive match
  on ``nom`` resolves to the canonical name; anything else is stored as
  declared, and a plant outside the inventory never enters a Conseil
  (guaranteed structurally by the advice pipeline, PRD F4).
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from agentjardinier.sources import SOURCES
from agentjardinier.thresholds import RoomThresholds, Thresholds

DEFAULT_INVENTORY_PATH = Path("config/inventory.yaml")

_ROOM_ENTITY_IDS = frozenset(
    source.entity_id for source in SOURCES if source.kind == "climate"
)
_REQUIREMENT_KEYS = ("air_sec", "air_humide", "froid", "chaud")
_REQUIRED_FIELDS = (
    "id",
    "nom",
    "espece",
    "piece",
    "exigences",
    "lumiere",
    "groupe",
    "arrosage",
    "saisonnalite",
)
_OPTIONAL_FIELDS = (
    "pot",
    "note",
    "a_documenter",
    "emplacement",
    "pot_matiere",
    "date_acquisition",
    "substrat",
    "humidite_cible",
)
# Identity fields added by the DA-redesign grilling (Q13, 2026-11-22): all
# optional, all descriptive, none read by a rule (the État computation is
# untouched). ``pot_matiere`` is a closed vocabulary; the UI shows the
# French labels, the YAML stores the slug.
_POT_MATIERES = ("terracotta", "ceramique", "plastique", "reserve_eau")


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
    lumiere: str
    groupe: str
    arrosage: str
    saisonnalite: str
    pot: str | None = None
    note: str | None = None
    emplacement: str | None = None
    pot_matiere: str | None = None
    date_acquisition: str | None = None
    substrat: str | None = None
    humidite_cible: float | None = None
    a_documenter: bool = False


class Inventory:
    """The loaded plants with lookups and per-plant threshold resolution."""

    def __init__(self, plants: list[Plant]) -> None:
        self.plants = plants
        self.by_id: dict[str, Plant] = {plant.id: plant for plant in plants}
        self.by_nom: dict[str, Plant] = {
            plant.nom.casefold(): plant for plant in plants
        }

    def get(self, plant_id: str) -> Plant | None:
        return self.by_id.get(plant_id)

    def resolved_thresholds(
        self, plant: Plant, thresholds: Thresholds
    ) -> RoomThresholds:
        """Species > room > defaults, key by key (verdict #9, M1 precedent)."""
        base = thresholds.for_entity(plant.piece)
        req = plant.exigences
        return RoomThresholds(
            air_sec=base.air_sec if req.air_sec is None else req.air_sec,
            air_humide=base.air_humide if req.air_humide is None else req.air_humide,
            froid=base.froid if req.froid is None else req.froid,
            chaud=base.chaud if req.chaud is None else req.chaud,
        )

    def resolve_nom(self, label: str) -> str:
        """Canonical ``nom`` on exact case-insensitive match, else as declared.

        Tolerant by design (verdict #9): the stored label stays a free-form
        truth of what was declared; only an unambiguous match canonicalizes.
        """
        plant = self.by_nom.get(label.strip().casefold())
        return plant.nom if plant is not None else label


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
    if piece not in _ROOM_ENTITY_IDS:
        raise ValueError(
            f"{context}: unknown piece {piece!r}: piece keys must be measured "
            f"climate entity_ids from SPEC.md ({sorted(_ROOM_ENTITY_IDS)})"
        )
    if "exigences" not in raw:
        raise ValueError(f"{context}: missing field 'exigences'")
    exigences = _requirement(raw["exigences"], f"{context}.exigences")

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

    return Plant(
        id=plant_id,
        nom=nom,
        espece=espece,
        piece=piece,
        exigences=exigences,
        lumiere=_text(raw, "lumiere", context),
        groupe=_text(raw, "groupe", context),
        arrosage=_text(raw, "arrosage", context),
        saisonnalite=_text(raw, "saisonnalite", context),
        pot=_optional_text(raw, "pot", context),
        note=_optional_text(raw, "note", context),
        emplacement=_optional_text(raw, "emplacement", context),
        pot_matiere=pot_matiere,
        date_acquisition=_optional_date(raw, "date_acquisition", context),
        substrat=_optional_text(raw, "substrat", context),
        humidite_cible=humidite_cible,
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
