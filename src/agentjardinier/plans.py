"""Plans of the house and the garden: shapes of rooms and zones (ADR 0017).

``config/plans.yaml`` holds two plans (``interieur``, ``exterieur``), each a
list of polygon shapes in the plan's own coordinate space. A ``piece`` shape
carries the id of a room of the registry (``rooms.py``), a ``zone`` shape the
id of an outdoor Zone, a ``decor`` shape (walls, pool, cupboards...) carries
none. The plan is a human view: nothing here feeds the Boucle.

The file may also declare rooms and zones created from the app
(``pieces`` / ``zones`` sections): ``rooms.load_rooms`` merges them into the
registry, so ``rooms.yaml`` stays hand-written (ADR 0017). This module reads
the ``plans`` section only and checks every ``ref`` against that registry,
which must be configured first.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from agentjardinier import rooms

DEFAULT_PLANS_PATH = Path("config/plans.yaml")

PLAN_IDS = ("interieur", "exterieur")
SHAPE_TYPES = ("piece", "zone", "decor")
# How a decor shape is drawn: garden ground, building, water, paving.
DECOR_STYLES = ("jardin", "bati", "eau", "dalle")
ABRIS_VALEURS = rooms.ABRIS
_ID_PATTERN = re.compile(r"[a-z0-9_]+")
_TOP_KEYS = {"plans", "pieces", "zones"}  # pieces/zones are read by rooms.py


@dataclass(frozen=True)
class Shape:
    id: str
    type: str  # one of SHAPE_TYPES
    points: tuple[tuple[float, float], ...]
    ref: str | None = None  # room id (piece) or zone id (zone); None for decor
    # A decor shape's name; on a piece/zone shape, an override of the name the
    # registry gives (a hand-written room can be renamed on the plan only).
    label: str | None = None
    masque: bool = False  # visual only: hidden shapes stay in the data
    style: str | None = None  # decor only, one of DECOR_STYLES


@dataclass(frozen=True)
class Plan:
    id: str
    label: str
    largeur: float
    hauteur: float
    # Direction of the north on the plan, degrees clockwise from the top.
    nord: float
    shapes: tuple[Shape, ...] = ()


@dataclass(frozen=True)
class PlanRegistry:
    plans: tuple[Plan, ...] = ()
    # Rooms and zones created from the app, as written in the file; they are
    # parsed by ``rooms.load_rooms`` (ADR 0017) and only carried here so that
    # a write gives them back.
    pieces: tuple[dict[str, Any], ...] = ()
    zones: tuple[dict[str, Any], ...] = ()


EMPTY = PlanRegistry()


def _number(raw: Any, name: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{name} must be a number, got {raw!r}")
    return float(raw)


def _points(raw: Any, where: str, largeur: float, hauteur: float) -> tuple[tuple[float, float], ...]:
    if not isinstance(raw, list) or len(raw) < 3:
        raise ValueError(f"{where}: 'points' must be a list of at least 3 [x, y]")
    points = []
    for i, item in enumerate(raw):
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError(f"{where}.points[{i}] must be [x, y]")
        x = _number(item[0], f"{where}.points[{i}].x")
        y = _number(item[1], f"{where}.points[{i}].y")
        if not (0 <= x <= largeur and 0 <= y <= hauteur):
            raise ValueError(f"{where}.points[{i}] is outside the plan")
        points.append((x, y))
    return tuple(points)


def _shape(raw: Any, where: str, plan_id: str, largeur: float, hauteur: float) -> Shape:
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a mapping")
    unknown = set(raw) - {"id", "type", "ref", "label", "points", "masque", "style"}
    if unknown:
        raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
    shape_id = raw.get("id")
    if not isinstance(shape_id, str) or _ID_PATTERN.fullmatch(shape_id) is None:
        raise ValueError(f"{where}: 'id' must be a snake_case slug, got {shape_id!r}")
    shape_type = raw.get("type")
    if shape_type not in SHAPE_TYPES:
        raise ValueError(f"{where}: 'type' must be one of {list(SHAPE_TYPES)}")
    ref = raw.get("ref")
    label = raw.get("label")
    if shape_type == "decor":
        if ref is not None:
            raise ValueError(f"{where}: a decor shape has no 'ref'")
        if label is not None and (not isinstance(label, str) or not label.strip()):
            raise ValueError(f"{where}: 'label' must be a non-empty string")
    else:
        if not isinstance(ref, str):
            raise ValueError(f"{where}: a {shape_type} shape needs a 'ref'")
        if label is not None and (not isinstance(label, str) or not label.strip()):
            raise ValueError(f"{where}: 'label' must be a non-empty string")
        if shape_type == "piece":
            if plan_id != "interieur":
                raise ValueError(f"{where}: a piece shape belongs to the 'interieur' plan")
            if ref not in rooms.known_room_ids() or rooms.is_outdoor(ref):
                raise ValueError(f"{where}: {ref!r} is not an indoor room of the registry")
        else:
            if plan_id != "exterieur":
                raise ValueError(f"{where}: a zone shape belongs to the 'exterieur' plan")
            if rooms.zone_by_id(ref) is None:
                raise ValueError(f"{where}: {ref!r} is not a zone of the registry")
    style = raw.get("style")
    if style is not None and (shape_type != "decor" or style not in DECOR_STYLES):
        raise ValueError(f"{where}: 'style' applies to a decor shape and is one of {list(DECOR_STYLES)}")
    masque = raw.get("masque", False)
    if not isinstance(masque, bool):
        raise ValueError(f"{where}: 'masque' must be a boolean")
    return Shape(
        id=shape_id,
        type=shape_type,
        points=_points(raw.get("points"), where, largeur, hauteur),
        ref=ref,
        label=None if label is None else label.strip(),
        masque=masque,
        style=style,
    )


def _plan(plan_id: str, raw: Any) -> Plan:
    where = f"plans.{plan_id}"
    if plan_id not in PLAN_IDS:
        raise ValueError(f"unknown plan {plan_id!r} (expected {list(PLAN_IDS)})")
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a mapping")
    unknown = set(raw) - {"label", "largeur", "hauteur", "nord", "formes"}
    if unknown:
        raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
    label = raw.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{where}: 'label' is required")
    largeur = _number(raw.get("largeur"), f"{where}.largeur")
    hauteur = _number(raw.get("hauteur"), f"{where}.hauteur")
    if largeur <= 0 or hauteur <= 0:
        raise ValueError(f"{where}: 'largeur' and 'hauteur' must be > 0")
    nord = _number(raw.get("nord", 0), f"{where}.nord")
    if not 0 <= nord < 360:
        raise ValueError(f"{where}: 'nord' must be in [0, 360[")
    formes = raw.get("formes") or []
    if not isinstance(formes, list):
        raise ValueError(f"{where}: 'formes' must be a list")
    shapes = tuple(
        _shape(item, f"{where}.formes[{i}]", plan_id, largeur, hauteur)
        for i, item in enumerate(formes)
    )
    ids = [s.id for s in shapes]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{where}: duplicate shape id")
    refs = [s.ref for s in shapes if s.ref is not None]
    if len(set(refs)) != len(refs):
        raise ValueError(f"{where}: a room or zone has more than one shape")
    return Plan(id=plan_id, label=label.strip(), largeur=largeur, hauteur=hauteur, nord=nord, shapes=shapes)


def load_plans(path: Path = DEFAULT_PLANS_PATH) -> PlanRegistry:
    """Load ``plans.yaml``. Absent file = no plan; invalid = exit.

    The rooms registry must be configured first (shapes reference it).
    """
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return EMPTY
    except yaml.YAMLError as exc:
        raise SystemExit(f"Plans file {path} is not valid YAML: {exc}") from exc
    if raw is None:
        return EMPTY
    if not isinstance(raw, dict):
        raise SystemExit(f"Plans file {path} must contain a mapping.")
    try:
        unknown = set(raw) - _TOP_KEYS
        if unknown:
            raise ValueError(f"unknown top-level keys {sorted(unknown)}")
        plans_raw = raw.get("plans") or {}
        if not isinstance(plans_raw, dict):
            raise ValueError("'plans' must be a mapping")
        plans = tuple(_plan(str(plan_id), item) for plan_id, item in plans_raw.items())
        pieces = tuple(raw.get("pieces") or [])
        zones = tuple(raw.get("zones") or [])
    except ValueError as exc:
        raise SystemExit(f"Plans file {path} is invalid: {exc}") from exc
    return PlanRegistry(plans=plans, pieces=pieces, zones=zones)


def plans_payload(registry: PlanRegistry) -> dict[str, object]:
    """The ``GET /plans`` body: labels resolved from the rooms registry."""

    def label(shape: Shape) -> str | None:
        if shape.label is not None:
            return shape.label
        if shape.type == "piece" and shape.ref is not None:
            return rooms.room_label(shape.ref)
        if shape.type == "zone":
            found = rooms.zone_by_id(shape.ref)
            return None if found is None else found[1].label
        return shape.label

    return {
        "plans": [
            {
                "id": plan.id,
                "label": plan.label,
                "largeur": plan.largeur,
                "hauteur": plan.hauteur,
                "nord": plan.nord,
                "formes": [
                    {
                        "id": s.id,
                        "type": s.type,
                        "ref": s.ref,
                        "label": label(s),
                        "points": [list(p) for p in s.points],
                        "masque": s.masque,
                        "style": s.style,
                    }
                    for s in plan.shapes
                ],
            }
            for plan in registry.plans
        ]
    }
