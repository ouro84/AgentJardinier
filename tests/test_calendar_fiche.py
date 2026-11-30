"""The fiche's calendar fields override config/calendar.yaml (ADR 0009, #65)."""

from pathlib import Path

from agentjardinier.alerts import open_note, open_windows
from agentjardinier.calendar import load_calendar
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.species import fiche_depuis_dict

REPO_ROOT = Path(__file__).resolve().parents[1]
CALENDAR = load_calendar(REPO_ROOT / "config" / "calendar.yaml")


def _fiche(espece: str, **calendrier):
    return fiche_depuis_dict(
        {
            "espece": espece,
            "rang": "espece",
            "noms_communs": ["Test"],
            "synonymes": [],
            "groupe": "A",
            "lumiere": "moyen",
            "arrosage": "sec sur 2 cm",
            "saisonnalite": "repos",
            "exigences": {},
            "sources": ["https://example.org/fiche"],
            **calendrier,
        },
        auteur="amorce",
        revise_le="2026-11-30T00:00:00+00:00",
    )


def _plant(espece: str, fiche) -> Plant:
    inventory = Inventory(
        [Plant(id="p", nom="P", espece=espece, piece="climate.salon", exigences=PlantRequirements())],
        [fiche],
    )
    return inventory.plants[0]


def test_fiche_window_replaces_the_default():
    plant = _plant("Peperomia obtusifolia", _fiche("Peperomia obtusifolia", fenetres={"taille": [6]}))
    assert "taille" in [a for a, _w in open_windows(plant, CALENDAR, 6)]
    assert "taille" not in [a for a, _w in open_windows(plant, CALENDAR, 3)]
    window = dict(open_windows(plant, CALENDAR, 6))["taille"]
    assert window.months_for(plant.espece) == (6,)


def test_fiche_window_overrides_a_calendar_exception():
    # calendar.yaml: Hedera helix taille [4]; the fiche says [5].
    plant = _plant("Hedera helix", _fiche("Hedera helix", fenetres={"taille": [5]}))
    assert "taille" in [a for a, _w in open_windows(plant, CALENDAR, 5)]
    assert "taille" not in [a for a, _w in open_windows(plant, CALENDAR, 4)]


def test_without_fiche_window_the_calendar_exception_holds():
    plant = _plant("Hedera helix", _fiche("Hedera helix"))
    assert "taille" in [a for a, _w in open_windows(plant, CALENDAR, 4)]


def test_fiche_guidance_is_the_note():
    plant = _plant(
        "Peperomia obtusifolia",
        _fiche("Peperomia obtusifolia", guidance={"fenetre": [12], "texte": "rentrer du balcon"}),
    )
    note = open_note(plant, CALENDAR, 12)
    assert note is not None and note.texte == "rentrer du balcon"
    assert open_note(plant, CALENDAR, 6) is None


def test_fiche_engrais_window_is_per_plant():
    plant = _plant("Peperomia obtusifolia", _fiche("Peperomia obtusifolia", fenetres={"engrais": [5, 6]}))
    assert CALENDAR.engrais_ouvert(5, plant) is True
    assert CALENDAR.engrais_ouvert(8, plant) is False
    assert CALENDAR.engrais_ouvert(8) is True  # default window (avril-septembre)
