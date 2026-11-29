"""Agent's sourced memory: species matching and seed validation (ADR 0008, #21).

Zero network; the seed is the versioned migrations/seeds/especes_v1.yaml.
"""

from pathlib import Path

import pytest

from agentjardinier.species import (
    SpeciesError,
    charger_amorce,
    fiche_depuis_dict,
    normaliser,
    rattacher,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
AMORCE = REPO_ROOT / "migrations" / "seeds" / "especes_v1.yaml"


@pytest.fixture(scope="module")
def fiches():
    return charger_amorce(AMORCE)


def test_seed_holds_the_25_sourced_fiches(fiches):
    assert len(fiches) == 25
    assert all(f.sources for f in fiches)
    assert all(s.startswith(("https://", "http://")) for f in fiches for s in f.sources)


def test_normaliser_keeps_the_binomial():
    assert normaliser("Epipremnum aureum 'Marble Queen'") == "epipremnum aureum"
    assert normaliser("  Kalanchoë  blossfeldiana ") == "kalanchoe blossfeldiana"
    assert normaliser("Phalaenopsis × hybrida") == "phalaenopsis hybrida"
    assert normaliser("Goeppertia spp.") == "goeppertia"


@pytest.mark.parametrize(
    ("nom", "attendu"),
    [
        ("Epipremnum aureum", "Epipremnum aureum"),
        ("epipremnum aureum 'Neon'", "Epipremnum aureum"),
        ("Sansevieria trifasciata", "Dracaena trifasciata"),  # old binomial
        ("Yucca elephantipes", "Yucca gigantea"),
        ("Goeppertia orbifolia", "Goeppertia"),  # genus-level fiche
        ("Calathea makoyana", "Goeppertia"),  # genus synonym
        ("Phalaenopsis amabilis", "Phalaenopsis"),
    ],
)
def test_rattacher_finds_the_fiche(fiches, nom, attendu):
    fiche = rattacher(nom, fiches)
    assert fiche is not None
    assert fiche.espece == attendu


@pytest.mark.parametrize(
    "nom",
    ["Sansevieria cylindrica", "Monstera adansonii", "Planta inventa", "", "Ficus"],
)
def test_rattacher_never_guesses(fiches, nom):
    # Same genus, other species: no fiche - never invent (ADR 0008).
    assert rattacher(nom, fiches) is None


def test_fiche_without_source_is_refused():
    with pytest.raises(SpeciesError, match="sources"):
        fiche_depuis_dict(
            {
                "espece": "Planta inventa",
                "rang": "espece",
                "noms_communs": ["Inventée"],
                "synonymes": [],
                "groupe": "A",
                "lumiere": "moyen",
                "arrosage": "sec sur 2 cm",
                "saisonnalite": "repos hivernal",
                "exigences": {},
                "sources": [],
            },
            auteur="test",
            revise_le="2026-11-29T00:00:00+00:00",
        )


def test_fiche_with_unknown_group_or_threshold_is_refused():
    base = {
        "espece": "Planta inventa",
        "rang": "espece",
        "noms_communs": ["Inventée"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen",
        "arrosage": "sec sur 2 cm",
        "saisonnalite": "repos hivernal",
        "exigences": {},
        "sources": ["https://example.org/fiche"],
    }
    with pytest.raises(SpeciesError, match="groupe"):
        fiche_depuis_dict({**base, "groupe": "Z"}, auteur="t", revise_le="x")
    with pytest.raises(SpeciesError, match="exigences"):
        fiche_depuis_dict({**base, "exigences": {"pluie": 3}}, auteur="t", revise_le="x")
    with pytest.raises(SpeciesError, match="sources"):
        fiche_depuis_dict({**base, "sources": ["ftp://x"]}, auteur="t", revise_le="x")
