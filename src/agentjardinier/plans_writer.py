"""Plans writer (ADR 0017): the app writes ``config/plans.yaml``.

Same contract as the inventory writer: the candidate text is written next to
the file, checked by loading it back (rooms and plans, the start-up
validation), then moved over the file atomically. Nothing but ``plans.yaml``
is ever written: ``rooms.yaml`` stays hand-written.
"""

import os
from pathlib import Path

import yaml

from agentjardinier import rooms
from agentjardinier.plans import PlanRegistry, load_plans
from agentjardinier.rooms import RoomRegistry, load_rooms

_HEADER = (
    "# Plans de la maison et du jardin — AgentJardinier (ADR 0017).\n"
    "# Écrit par l'app (vue Plan, mode modification) : validé avant écriture.\n"
    "# Formes en polygones dans le repère propre de chaque plan (x vers la droite,\n"
    "# y vers le bas). `nord` : direction du nord, en degrés dans le sens horaire\n"
    "# depuis le haut. `pieces` et `zones` : pièces estimées et zones créées ici\n"
    "# (celles de rooms.yaml ne se changent pas depuis l'app).\n"
    "\n"
)


def serialize(registry: PlanRegistry, header: str = _HEADER) -> str:
    plans: dict[str, object] = {}
    for plan in registry.plans:
        formes = []
        for shape in plan.shapes:
            entry: dict[str, object] = {"id": shape.id, "type": shape.type}
            if shape.ref is not None:
                entry["ref"] = shape.ref
            if shape.label is not None:
                entry["label"] = shape.label
            entry["points"] = [[_num(x), _num(y)] for x, y in shape.points]
            if shape.style is not None:
                entry["style"] = shape.style
            if shape.masque:
                entry["masque"] = True
            formes.append(entry)
        plans[plan.id] = {
            "label": plan.label,
            "largeur": _num(plan.largeur),
            "hauteur": _num(plan.hauteur),
            "nord": _num(plan.nord),
            "formes": formes,
        }
    body: dict[str, object] = {"plans": plans}
    if registry.pieces:
        body["pieces"] = list(registry.pieces)
    if registry.zones:
        body["zones"] = list(registry.zones)
    return header + yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=100)


def _num(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(value, 2)


def write_plans(
    path: Path, rooms_path: Path, registry: PlanRegistry
) -> tuple[PlanRegistry, RoomRegistry]:
    """Validate, write atomically; return the plans and the rooms registry now in force.

    Raises ValueError on any invalid content (nothing touches ``path``). The
    live rooms registry is replaced by the candidate's (the new rooms and
    zones exist at once, no restart) and put back if the candidate fails.
    """
    candidate = path.with_name(path.name + ".tmp")
    candidate.write_text(serialize(registry), encoding="utf-8")
    previous = rooms.get_registry()
    try:
        fresh_rooms = load_rooms(rooms_path, candidate)
        rooms.configure(fresh_rooms)
        fresh_plans = load_plans(candidate)
    except SystemExit as exc:
        rooms.configure(previous)
        candidate.unlink(missing_ok=True)
        raise ValueError(str(exc)) from exc
    os.replace(candidate, path)
    return fresh_plans, fresh_rooms
