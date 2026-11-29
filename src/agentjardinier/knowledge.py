"""Knowledge coverage: inventory species vs the agent's sourced memory.

Issue #9, re-pointed by ADR 0008 (issue #21). The reference is the Fiche
espèce memory (seed: ``migrations/seeds/especes_v1.yaml``), no longer the
markdown doc, which stays as a narrative archive. A repo/CI surface only:
the boot never depends on it. A species without a fiche must carry
``a_documenter: true`` - an Ébauche, completed by Hermes (#65).
"""

from agentjardinier.inventory import Plant
from agentjardinier.species import FicheEspece, rattacher


def coverage_gaps(plants: list[Plant], fiches: list[FicheEspece]) -> list[str]:
    """Plant entries whose species has no Fiche espèce and no marker."""
    gaps: list[str] = []
    for plant in plants:
        if plant.a_documenter or rattacher(plant.espece, fiches) is not None:
            continue
        gaps.append(
            f"plant '{plant.id}' (espece '{plant.espece}') has no Fiche espèce in"
            " the agent's memory and carries no 'a_documenter: true' marker: add"
            " the sourced fiche (ADR 0008, issue #65) or set the marker"
        )
    return gaps
