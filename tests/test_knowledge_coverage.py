"""Knowledge coverage: inventory species vs docs/knowledge fiches (issue #9).

Repo/CI surface only - the boot never depends on the knowledge doc
(verdict #9: structural validation only, the inventory is self-carried).
"""

from pathlib import Path

from agentjardinier.inventory import Plant, PlantRequirements, load_inventory
from agentjardinier.knowledge import coverage_gaps

REPO_ROOT = Path(__file__).resolve().parents[1]

KNOWLEDGE_TEXT = (
    REPO_ROOT / "docs" / "knowledge" / "entretien-plantes-interieures.md"
).read_text(encoding="utf-8")


def _plant(espece: str = "Epipremnum aureum", a_documenter: bool = False) -> Plant:
    return Plant(
        id="plante_test",
        nom="Plante Test",
        espece=espece,
        piece="climate.salon",
        exigences=PlantRequirements(froid=13),
        lumiere="moyen",
        groupe="A",
        arrosage="sec sur 2-3 cm",
        saisonnalite="repos hivernal",
        a_documenter=a_documenter,
    )


def test_shipped_inventory_is_fully_documented():
    """The real inventory needs no marker: every species has a fiche."""
    inventory = load_inventory(REPO_ROOT / "config" / "inventory.yaml")
    assert coverage_gaps(inventory.plants, KNOWLEDGE_TEXT) == []


def test_undocumented_species_without_marker_is_a_gap():
    gaps = coverage_gaps([_plant(espece="Planta inventa")], KNOWLEDGE_TEXT)
    assert len(gaps) == 1
    assert "'plante_test'" in gaps[0]
    assert "a_documenter" in gaps[0]


def test_marker_silences_the_gap():
    gaps = coverage_gaps([_plant(espece="Planta inventa", a_documenter=True)], KNOWLEDGE_TEXT)
    assert gaps == []


def test_documented_species_is_no_gap():
    # A species with a fiche in docs/knowledge (referenced in italics).
    gaps = coverage_gaps([_plant(espece="Kalanchoe blossfeldiana")], KNOWLEDGE_TEXT)
    assert gaps == []


def test_partial_species_names_do_not_count_as_documented():
    # The signal is the exact italic latin name, not a substring.
    gaps = coverage_gaps([_plant(espece="Epipremnum aureum varius")], KNOWLEDGE_TEXT)
    assert len(gaps) == 1


def test_calendar_window_exceptions_are_documented_species():
    """The calendar cites only species the knowledge doc actually describes.

    The .md is the primary source (verdict #26): an exception naming an
    undocumented species would be an invented value, repo-law violation.
    """
    from agentjardinier.calendar import load_calendar

    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    for window in calendar.fenetres.values():
        for espece in window.exceptions:
            assert f"*{espece}*" in KNOWLEDGE_TEXT, (
                f"{espece} cited in calendar.yaml is not documented in the"
                " knowledge doc (enrich the doc or drop the exception)"
            )
    for espece in calendar.notes:
        assert f"*{espece}*" in KNOWLEDGE_TEXT, (
            f"{espece} cited in calendar.yaml notes is not documented in the"
            " knowledge doc (enrich the doc or drop the note)"
        )
