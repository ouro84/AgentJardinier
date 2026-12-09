"""Inventory writer (M3, F13): the UI form writes the YAML in volume.

Locked at grilling 2026-11-20 (Q1): the mounted ``config/`` directory is
writable; every write validates the candidate content IN MEMORY first
(one parse = the exact validation of ``load_inventory``), then replaces
the file atomically (tmp file + ``os.replace`` on the same volume), then
hands the fresh ``Inventory`` back for the caller to swap into
``app.state`` - no reload endpoint, the write reloads.

Atomicity is the point: a truncated YAML would fail the next boot, and
``os.replace`` inside a writable directory is the only atomic primitive a
bind mount gives (a single-file bind mount over ``:ro`` cannot be
replaced by rename). The whole-directory trade-off (thresholds.yaml and
calendar.yaml lose the mount-level ``:ro``) is compensated in code: no
write path exists for them, and tests pin that.

The git copy stays the canonical annotated history (ADR 0007); the
mounted file is what the service reads.
"""

import os
from pathlib import Path

import yaml

from agentjardinier.inventory import Inventory, Plant, inventory_from_yaml

_HEADER = (
    "# Inventaire — la vérité sur les plantes suivies (ADR 0007).\n"
    "# Écrit par l'UI (M3) : validé avant écriture. La version git reste\n"
    "# canonique pour l'historique annoté ; pensez à committer vos changements.\n"
    "\n"
)


def serialize(plants: list[Plant]) -> str:
    """Canonical YAML serialization: contract field order, partial exigences.

    Descriptive fields (arrosage, saisonnalite...) keep their line breaks
    via the YAML literal-ish block style ``safe_dump`` chooses for
    multiline strings; optional fields are omitted when absent, and
    ``a_documenter`` is written only when true - same semantics as the
    hand-maintained file.
    """
    data = []
    for plant in plants:
        entry: dict[str, object] = {
            "id": plant.id,
            "nom": plant.nom,
            "espece": plant.espece,
            "piece": plant.piece,
        }
        # Overrides of the Fiche espèce only (ADR 0008): absent = the fiche.
        exigences = {
            key: getattr(plant.exigences, key)
            for key in ("air_sec", "air_humide", "froid", "chaud")
            if getattr(plant.exigences, key) is not None
        }
        if exigences:
            entry["exigences"] = exigences
        for key in ("lumiere", "groupe", "arrosage", "saisonnalite"):
            if getattr(plant, key) is not None:
                entry[key] = getattr(plant, key)
        if plant.pot is not None:
            entry["pot"] = plant.pot
        if plant.note is not None:
            entry["note"] = plant.note
        if plant.emplacement is not None:
            entry["emplacement"] = plant.emplacement
        if plant.pot_matiere is not None:
            entry["pot_matiere"] = plant.pot_matiere
        if plant.date_acquisition is not None:
            entry["date_acquisition"] = plant.date_acquisition
        if plant.substrat is not None:
            entry["substrat"] = plant.substrat
        if plant.humidite_cible is not None:
            entry["humidite_cible"] = plant.humidite_cible
        for key in ("zone", "mode", "hivernage", "piece_hiver", "arrosage_exterieur"):
            if getattr(plant, key) is not None:
                entry[key] = getattr(plant, key)
        if plant.fragile_vent:
            entry["fragile_vent"] = True
        if plant.position is not None:
            entry["position"] = {"x": plant.position[0], "y": plant.position[1]}
        if plant.a_documenter:
            entry["a_documenter"] = True
        data.append(entry)
    body = yaml.safe_dump(
        {"plants": data}, allow_unicode=True, sort_keys=False, width=100
    )
    return _HEADER + body


def write_inventory(path: Path, plants: list[Plant]) -> Inventory:
    """Validate the candidate, write atomically, return the fresh Inventory.

    Raises ValueError on invalid content (nothing touches the disk); the
    caller maps it to a 422. OSError on write failure propagates (503).
    """
    text = serialize(plants)
    inventory = inventory_from_yaml(text)  # validate BEFORE any disk change
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)  # atomic: same directory, same volume
    return inventory
