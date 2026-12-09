"""Editing the plans from the app (ADR 0017): pure operations on a PlanRegistry.

Each operation returns a new registry and touches no file; the caller writes it
(``plans_writer``) and checks it by loading it back, which applies the same
validation as the start-up load (ids, plan bounds, one shape per room).

Creating a shape creates what it stands for: an estimated room (indoor plan) or
a Zone of an outdoor room (garden plan), kept in ``plans.yaml`` so that
``rooms.yaml`` stays hand-written. A room or Zone declared in ``rooms.yaml``
cannot be changed or removed from here: it can be renamed on the plan only (a
label on its shape) and hidden.
"""

import re
import unicodedata
from dataclasses import replace
from typing import Any

from agentjardinier import rooms
from agentjardinier.plans import ABRIS_VALEURS, Plan, PlanRegistry, Shape

Points = tuple[tuple[float, float], ...]


class PlanEditError(ValueError):
    """The edit cannot be done as asked (unknown plan or shape, not editable...)."""


class PlanNotFound(PlanEditError):
    """Unknown plan or shape."""


def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", plain.lower()).strip("_") or "forme"


def unique(slug: str, taken: set[str]) -> str:
    candidate, n = slug, 2
    while candidate in taken:
        candidate, n = f"{slug}_{n}", n + 1
    return candidate


def fit_repere(registry: PlanRegistry, plan: Plan) -> tuple[float, float, float] | None:
    """Scale and offset taking plan units to the x/y of ``rooms.yaml``.

    The two coordinate systems differ (the x/y are sensor positions on another
    rendering of the house). A least-squares fit, with one scale and no
    rotation, over the hand-written rooms that have a shape on this plan, is
    precise to about the size of a room: enough to weigh a new room's climate
    estimate. None when fewer than two rooms can be compared.
    """
    created = {p.get("id") for p in registry.pieces}
    by_id = {r.id: r for r in rooms.get_registry().rooms}
    pairs = []
    for shape in plan.shapes:
        room = by_id.get(shape.ref) if shape.type == "piece" else None
        if room is None or room.x is None or room.y is None or room.id in created:
            continue
        cx, cy = centre(shape.points)
        pairs.append((cx, cy, room.x, room.y))
    if len(pairs) < 2:
        return None
    n = len(pairs)
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    rx = sum(p[2] for p in pairs) / n
    ry = sum(p[3] for p in pairs) / n
    spread = sum((p[0] - mx) ** 2 + (p[1] - my) ** 2 for p in pairs)
    if spread == 0:
        return None
    scale = sum((p[0] - mx) * (p[2] - rx) + (p[1] - my) * (p[3] - ry) for p in pairs) / spread
    return scale, rx - scale * mx, ry - scale * my


def centre(points: Points) -> tuple[float, float]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def _plan(registry: PlanRegistry, plan_id: str) -> Plan:
    plan = next((p for p in registry.plans if p.id == plan_id), None)
    if plan is None:
        raise PlanNotFound(f"Plan inconnu : {plan_id!r}.")
    return plan


def _with_plan(registry: PlanRegistry, plan: Plan, **changes: Any) -> PlanRegistry:
    plans = tuple(replace(plan, **changes) if p.id == plan.id else p for p in registry.plans)
    return replace(registry, plans=plans)


def _taken_ids(registry: PlanRegistry) -> set[str]:
    taken = {r.id for r in rooms.get_registry().rooms}
    taken |= {z.id for r in rooms.get_registry().rooms for z in r.zones}
    taken |= {p["id"] for p in registry.pieces} | {z["id"] for z in registry.zones}
    return taken


def add_shape(
    registry: PlanRegistry,
    plan_id: str,
    *,
    type: str,
    label: str,
    points: Points,
    parent: str | None = None,
    exposition: str | None = None,
    abri: str = "decouvert",
) -> PlanRegistry:
    plan = _plan(registry, plan_id)
    label = label.strip()
    if not label:
        raise PlanEditError("Un nom est requis.")
    shape_id = unique(slugify(label), {s.id for s in plan.shapes})
    pieces, zones = registry.pieces, registry.zones
    ref: str | None = None
    if type == "piece":
        if plan_id != "interieur":
            raise PlanEditError("Une pièce se dessine sur le plan intérieur.")
        ref = unique(slugify(label), _taken_ids(registry))
        fit = fit_repere(registry, plan)
        cx, cy = centre(points)
        x, y = (cx, cy) if fit is None else (fit[0] * cx + fit[1], fit[0] * cy + fit[2])
        pieces = (*pieces, {"id": ref, "label": label, "x": round(x), "y": round(y)})
    elif type == "zone":
        if plan_id != "exterieur":
            raise PlanEditError("Une zone se dessine sur le plan extérieur.")
        outdoor = rooms.outdoor_rooms()
        if parent is None and len(outdoor) == 1:
            parent = outdoor[0].id
        if parent is None or not any(r.id == parent for r in outdoor):
            raise PlanEditError("La pièce extérieure de la zone est requise.")
        if abri not in ABRIS_VALEURS:
            raise PlanEditError(f"abri doit valoir {list(ABRIS_VALEURS)}.")
        ref = unique(slugify(label), _taken_ids(registry))
        zone: dict[str, Any] = {"piece": parent, "id": ref, "label": label, "abri": abri}
        if exposition:
            zone["exposition"] = exposition.strip()
        zones = (*zones, zone)
    elif type != "decor":
        raise PlanEditError(f"Type de forme inconnu : {type!r}.")
    shape = Shape(
        id=shape_id,
        type=type,
        points=points,
        ref=ref,
        label=label if type == "decor" else None,
    )
    out = _with_plan(registry, plan, shapes=(*plan.shapes, shape))
    return replace(out, pieces=pieces, zones=zones)


def _find(plan: Plan, shape_id: str) -> Shape:
    shape = next((s for s in plan.shapes if s.id == shape_id), None)
    if shape is None:
        raise PlanNotFound(f"Forme inconnue : {shape_id!r}.")
    return shape


def update_shape(
    registry: PlanRegistry,
    plan_id: str,
    shape_id: str,
    *,
    points: Points | None = None,
    label: str | None = None,
    masque: bool | None = None,
    exposition: str | None = None,
    abri: str | None = None,
) -> PlanRegistry:
    plan = _plan(registry, plan_id)
    shape = _find(plan, shape_id)
    changes: dict[str, Any] = {}
    pieces = [dict(p) for p in registry.pieces]  # copies: a refused edit leaves no trace
    zones = [dict(z) for z in registry.zones]
    if points is not None:
        changes["points"] = points
    if masque is not None:
        changes["masque"] = masque
    if label is not None:
        label = label.strip()
        if not label:
            raise PlanEditError("Un nom est requis.")
        owned = next((d for d in (*pieces, *zones) if d["id"] == shape.ref), None)
        if owned is not None:
            owned["label"] = label  # a room made here: the name is the room's
            changes["label"] = None
        else:
            changes["label"] = label  # hand-written room: the plan's name only
    if exposition is not None or abri is not None:
        zone = next((z for z in zones if z["id"] == shape.ref), None) if shape.type == "zone" else None
        if zone is None:
            raise PlanEditError(
                "Exposition et abri se changent dans rooms.yaml pour une zone qui y est déclarée."
            )
        if abri is not None:
            if abri not in ABRIS_VALEURS:
                raise PlanEditError(f"abri doit valoir {list(ABRIS_VALEURS)}.")
            zone["abri"] = abri
        if exposition is not None:
            if exposition.strip():
                zone["exposition"] = exposition.strip()
            else:
                zone.pop("exposition", None)
    out = _with_plan(
        registry,
        plan,
        shapes=tuple(replace(s, **changes) if s.id == shape_id else s for s in plan.shapes),
    )
    return replace(out, pieces=tuple(pieces), zones=tuple(zones))


def delete_shape(registry: PlanRegistry, plan_id: str, shape_id: str, occupied: bool) -> PlanRegistry:
    """Remove a shape (and the room or Zone made with it). Refused while plants live there."""
    plan = _plan(registry, plan_id)
    shape = _find(plan, shape_id)
    if occupied:
        raise PlanEditError("Des plantes vivent ici : déplace-les avant de supprimer la forme.")
    out = _with_plan(registry, plan, shapes=tuple(s for s in plan.shapes if s.id != shape_id))
    return replace(
        out,
        pieces=tuple(p for p in registry.pieces if p["id"] != shape.ref),
        zones=tuple(z for z in registry.zones if z["id"] != shape.ref),
    )
