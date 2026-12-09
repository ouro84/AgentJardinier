"""Moving a plant in or out of the garden (ADR 0014): Declarations ``rentree``
and ``sortie`` that change the plant's room.

Pure: ``apply_movement`` maps the raw plants to the raw plants after the move
and never touches a file or a store. The caller validates the result (the
inventory contract), records the Declaration and writes the inventory.

- ``rentree``: an outdoor plant in a pot comes inside; the destination is an
  indoor room (default: its ``piece_hiver``). The plant keeps what is its own
  (``mode``, ``hivernage``, ``piece_hiver``, ``fragile_vent``) but loses its
  ``zone``: an indoor plant has none.
- ``sortie``: a plant goes out; the destination is a Zone of an outdoor room
  (required). Its room becomes the Zone's room.
"""

from dataclasses import replace

from agentjardinier.inventory import Plant
from agentjardinier.rooms import is_outdoor, known_room_ids, room_label, zone_by_id

RENTREE = "rentree"
SORTIE = "sortie"
MOVEMENT_TYPES = (RENTREE, SORTIE)


class MovementError(Exception):
    """The move cannot be done as asked (unknown plant, wrong place, wrong mode)."""


def apply_movement(
    plants: list[Plant], plante: str, type_: str, destination: str | None
) -> tuple[list[Plant], Plant, str]:
    """(plants after the move, the moved plant, the destination label).

    ``plants`` are the RAW plants (what the YAML holds). ``plante`` is matched
    on the canonical ``nom`` or the ``id``, case-insensitively.
    """
    key = plante.strip().casefold()
    plant = next(
        (p for p in plants if p.nom.casefold() == key or p.id.casefold() == key), None
    )
    if plant is None:
        raise MovementError(
            f"Plante inconnue : {plante!r} - une rentrée ou une sortie ne se déclare"
            " que pour une plante de l'Inventaire."
        )
    if type_ == RENTREE:
        moved, label = _rentree(plant, destination)
    elif type_ == SORTIE:
        moved, label = _sortie(plant, destination)
    else:
        raise MovementError(f"Type de déplacement inconnu : {type_!r}")
    return [moved if p.id == plant.id else p for p in plants], moved, label


def _rentree(plant: Plant, destination: str | None) -> tuple[Plant, str]:
    if not is_outdoor(plant.piece):
        raise MovementError(
            f"{plant.nom} est déjà à l'intérieur ({room_label(plant.piece)}) : rien à rentrer."
        )
    if plant.mode == "pleine_terre":
        raise MovementError(f"{plant.nom} est en pleine terre : elle ne se rentre pas.")
    room = destination or plant.piece_hiver
    if room is None:
        raise MovementError(
            f"Pièce d'arrivée requise pour rentrer {plant.nom} (aucune pièce d'hiver"
            " n'est renseignée)."
        )
    if room not in known_room_ids() or is_outdoor(room):
        raise MovementError(
            f"Pièce d'arrivée inconnue ou extérieure : {room!r} - une plante se rentre"
            " dans une pièce d'intérieur."
        )
    # A new place: the position on the old plan means nothing (ADR 0017).
    return replace(plant, piece=room, zone=None, position=None), room_label(room)


def _sortie(plant: Plant, destination: str | None) -> tuple[Plant, str]:
    if is_outdoor(plant.piece):
        raise MovementError(f"{plant.nom} est déjà dehors ({room_label(plant.piece)}).")
    if destination is None:
        raise MovementError(
            f"Zone d'arrivée requise pour sortir {plant.nom} (une Zone d'une pièce"
            " extérieure)."
        )
    found = zone_by_id(destination)
    if found is None:
        raise MovementError(f"Zone inconnue : {destination!r}.")
    room, zone = found
    moved = replace(plant, piece=room.id, zone=zone.id, position=None)
    return moved, f"{zone.label} ({room.label})"
