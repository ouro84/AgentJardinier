"""Knowledge coverage: inventory species vs docs/knowledge fiches (issue #9).

A repo/CI surface only - the boot never depends on the knowledge doc
(verdict #9: structural validation only, the inventory is self-carried,
ADR 0007). The enrichment rule lives in ``docs/knowledge/README.md``: a
species missing from the doc must carry ``a_documenter: true`` in the
inventory, and any session seeing the gap enriches the doc by direct
commit (``docs:`` on main, no PR - explicit Arnaud decision).
"""

from pathlib import Path

from agentjardinier.inventory import Plant

KNOWLEDGE_DOC = Path("docs/knowledge/entretien-plantes-interieures.md")


def coverage_gaps(plants: list[Plant], knowledge_text: str) -> list[str]:
    """Plant entries whose species is undocumented and unmarked.

    The doc references a species by its latin name in markdown italics
    (summary table § 1.1 and fiche headers § 1.2); that exact presence is
    the coverage signal.
    """
    gaps: list[str] = []
    for plant in plants:
        if f"*{plant.espece}*" in knowledge_text:
            continue
        if plant.a_documenter:
            continue
        gaps.append(
            f"plant '{plant.id}' (espece '{plant.espece}') is not documented in "
            "docs/knowledge/ and carries no 'a_documenter: true' marker: enrich "
            "the knowledge doc (see docs/knowledge/README.md) or set the marker"
        )
    return gaps
