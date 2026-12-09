"""Placing a plant on a plan (ADR 0017): from a point to a room or a Zone.

Pure, like ``movement``: ``place`` maps the raw plants to the raw plants after
the placement and never touches a file. The caller validates the result (the
inventory contract) and writes the inventory.

The point is in percent of the plan's width and height. The visible room or
Zone shape under it (the last one drawn wins) decides where the plant lives:
dropping a plant into another room changes its room, into another Zone of the
garden changes its Zone, exactly like editing the plant. Going out or coming in
is not a placement: it stays the ``sortie`` and ``rentree`` Declarations
(ADR 0014), which also say the arrival.
"""

from dataclasses import replace

from agentjardinier.inventory import Plant
from agentjardinier.plans import Plan, PlanRegistry, Shape
from agentjardinier.rooms import room_label, zone_by_id


class PlacementError(ValueError):
    """The plant cannot be placed there (unknown, no room under the point, in/out)."""


def _contains(shape: Shape, x: float, y: float) -> bool:
    """Ray casting: is (x, y) inside the polygon (plan units)?"""
    inside = False
    points = shape.points
    for i, (x1, y1) in enumerate(points):
        x2, y2 = points[(i + 1) % len(points)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def locate(plan: Plan, x_pct: float, y_pct: float) -> Shape | None:
    """The visible room or Zone shape under a point given in percent."""
    x, y = x_pct / 100 * plan.largeur, y_pct / 100 * plan.hauteur
    for shape in reversed(plan.shapes):
        if shape.masque or shape.type == "decor":
            continue
        if _contains(shape, x, y):
            return shape
    return None


def place(
    plants: list[Plant],
    plant_id: str,
    plans: PlanRegistry,
    plan_id: str,
    x_pct: float,
    y_pct: float,
) -> tuple[list[Plant], Plant, str]:
    """(plants after the placement, the placed plant, the label of its place)."""
    plant = next((p for p in plants if p.id == plant_id), None)
    if plant is None:
        raise PlacementError(f"Plante inconnue : {plant_id!r}.")
    plan = next((p for p in plans.plans if p.id == plan_id), None)
    if plan is None:
        raise PlacementError(f"Plan inconnu : {plan_id!r}.")
    shape = locate(plan, x_pct, y_pct)
    if shape is None or shape.ref is None:
        raise PlacementError("Ce point n'est dans aucune pièce ni aucune zone du plan.")
    position = (round(x_pct, 2), round(y_pct, 2))
    outdoors = plant.zone is not None
    if shape.type == "piece":
        if outdoors:
            raise PlacementError(
                f"{plant.nom} est dehors : pour la rentrer, déclare une rentrée."
            )
        moved = replace(plant, piece=shape.ref, position=position)
        label = room_label(shape.ref)
    else:
        found = zone_by_id(shape.ref)
        if found is None:
            raise PlacementError(f"Zone inconnue : {shape.ref!r}.")
        if not outdoors:
            raise PlacementError(
                f"{plant.nom} est à l'intérieur : pour la sortir, déclare une sortie."
            )
        room, zone = found
        moved = replace(plant, piece=room.id, zone=zone.id, position=position)
        label = zone.label
    return [moved if p.id == plant_id else p for p in plants], moved, label


def unplace(plants: list[Plant], plant_id: str) -> tuple[list[Plant], Plant]:
    """Take a plant off the plan: it goes back to « à placer »."""
    plant = next((p for p in plants if p.id == plant_id), None)
    if plant is None:
        raise PlacementError(f"Plante inconnue : {plant_id!r}.")
    cleared = replace(plant, position=None)
    return [cleared if p.id == plant_id else p for p in plants], cleared
