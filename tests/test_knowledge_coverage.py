"""Knowledge coverage: inventory species vs the agent's sourced memory.

Issue #9, re-pointed by ADR 0008 (issue #21): the reference is no longer the
markdown doc (archived) but the Fiche espèce memory, seeded from
migrations/seeds/especes_v1.yaml. A species without a fiche must carry
``a_documenter: true`` (an Ébauche). Repo/CI surface only - the boot never
depends on it.
"""

from pathlib import Path

import pytest

from agentjardinier.inventory import Plant, PlantRequirements, load_inventory
from agentjardinier.knowledge import coverage_gaps
from agentjardinier.species import charger_amorce, rattacher

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def fiches():
    return charger_amorce(REPO_ROOT / "migrations" / "seeds" / "especes_v1.yaml")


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


def test_shipped_inventory_is_fully_documented(fiches):
    """The real inventory needs no marker: every species has a fiche."""
    inventory = load_inventory(REPO_ROOT / "config" / "inventory.yaml")
    assert coverage_gaps(inventory.plants, fiches) == []


def test_undocumented_species_without_marker_is_a_gap(fiches):
    gaps = coverage_gaps([_plant(espece="Planta inventa")], fiches)
    assert len(gaps) == 1
    assert "'plante_test'" in gaps[0]
    assert "a_documenter" in gaps[0]


def test_marker_silences_the_gap(fiches):
    gaps = coverage_gaps([_plant(espece="Planta inventa", a_documenter=True)], fiches)
    assert gaps == []


def test_documented_species_is_no_gap(fiches):
    assert coverage_gaps([_plant(espece="Kalanchoe blossfeldiana")], fiches) == []


def test_cultivar_of_a_documented_species_is_no_gap(fiches):
    # Matching works on the binomial (species.normaliser): a cultivar counts.
    assert coverage_gaps([_plant(espece="Epipremnum aureum 'Neon'")], fiches) == []


def test_other_species_of_a_documented_genus_is_a_gap(fiches):
    assert len(coverage_gaps([_plant(espece="Monstera adansonii")], fiches)) == 1


def test_calendar_species_have_a_fiche(fiches):
    """The calendar cites only species the agent's memory actually holds:
    an exception naming an undocumented species would be an invented value."""
    from agentjardinier.calendar import load_calendar

    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    cited = [e for w in calendar.fenetres.values() for e in w.exceptions] + list(calendar.notes)
    for espece in cited:
        assert rattacher(espece, fiches) is not None, (
            f"{espece} cited in calendar.yaml has no Fiche espèce"
            " (add the fiche or drop the exception)"
        )
