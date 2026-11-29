"""Inventory as overrides of the Fiche espèce (ADR 0008, issue #21 PR A2).

A plant keeps its identity and only what differs from its species fiche;
reads see the effective plant (override > fiche > room > default). A plant
whose species has no fiche is an Ébauche. Zero network.
"""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import yaml

from agentjardinier.alerts import guidance_sollicitations
from agentjardinier.calendar import load_calendar
from agentjardinier.care import care_schedule, due_care

from agentjardinier.inventory import (
    Inventory,
    Plant,
    PlantRequirements,
    load_inventory,
    overrides_only,
)
from agentjardinier.species import fiche_depuis_dict
from agentjardinier.thresholds import RoomThresholds, Thresholds

POTHOS = fiche_depuis_dict(
    {
        "espece": "Epipremnum aureum",
        "rang": "espece",
        "noms_communs": ["Pothos"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen, faible toléré",
        "arrosage": "sec sur 2-3 cm",
        "saisonnalite": "repos d'hiver",
        "exigences": {"froid": 13, "air_sec": 40},
        "sources": ["https://plants.ces.ncsu.edu/plants/epipremnum-aureum/"],
    },
    auteur="amorce",
    revise_le="2026-11-18T00:00:00+00:00",
)

REPO_ROOT = Path(__file__).resolve().parents[1]

THRESHOLDS = Thresholds(
    defaults=RoomThresholds(air_sec=35, air_humide=75, froid=10, chaud=32),
    overrides={"climate.salon": RoomThresholds(air_sec=38, air_humide=72, froid=12, chaud=30)},
)


def _plant(**kwargs) -> Plant:
    base = {
        "id": "pothos_bureau",
        "nom": "Pothos du bureau",
        "espece": "Epipremnum aureum",
        "piece": "climate.salon",
        "exigences": PlantRequirements(),
    }
    return Plant(**{**base, **kwargs})


# --- loader ---------------------------------------------------------------


def test_loader_accepts_identity_only(tmp_path: Path):
    path = tmp_path / "inventory.yaml"
    path.write_text(
        yaml.safe_dump(
            {"plants": [{"id": "pothos", "nom": "Pothos", "espece": "Epipremnum aureum", "piece": "climate.salon"}]}
        ),
        encoding="utf-8",
    )
    plant = load_inventory(path).raw_plants[0]
    assert plant.lumiere is None and plant.groupe is None
    assert plant.exigences == PlantRequirements()


def test_loader_still_requires_the_species(tmp_path: Path):
    path = tmp_path / "inventory.yaml"
    path.write_text(
        yaml.safe_dump({"plants": [{"id": "x", "nom": "X", "piece": "climate.salon"}]}), encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="missing field 'espece'"):
        load_inventory(path)


# --- effective plant ------------------------------------------------------


def test_effective_plant_takes_the_fiche_where_the_plant_is_silent():
    inventory = Inventory([_plant()], fiches=[POTHOS])
    plant = inventory.plants[0]
    assert plant.lumiere == "moyen, faible toléré"
    assert plant.groupe == "A"
    assert plant.a_documenter is False
    assert inventory.fiche_of(plant.id) is POTHOS


def test_plant_override_wins_over_the_fiche():
    inventory = Inventory(
        [_plant(lumiere="près de la baie vitrée", exigences=PlantRequirements(froid=15))], fiches=[POTHOS]
    )
    plant = inventory.plants[0]
    assert plant.lumiere == "près de la baie vitrée"
    assert inventory.resolved_thresholds(plant, THRESHOLDS) == RoomThresholds(
        air_sec=40, air_humide=72, froid=15, chaud=30
    )
    assert inventory.threshold_source(plant.id, "froid", THRESHOLDS) == "plante"
    assert inventory.threshold_source(plant.id, "air_sec", THRESHOLDS) == "espece"
    assert inventory.threshold_source(plant.id, "chaud", THRESHOLDS) == "piece"


def test_plant_without_fiche_is_an_ebauche_on_room_thresholds():
    inventory = Inventory([_plant(espece="Planta inventa")], fiches=[POTHOS])
    plant = inventory.plants[0]
    assert plant.a_documenter is True
    assert plant.groupe is None and plant.lumiere is None
    assert inventory.fiche_of(plant.id) is None
    assert inventory.resolved_thresholds(plant, THRESHOLDS) == THRESHOLDS.for_entity("climate.salon")


def test_raw_plants_keep_only_what_was_written():
    inventory = Inventory([_plant()], fiches=[POTHOS])
    assert inventory.raw_plants[0].lumiere is None
    assert inventory.with_plants(inventory.raw_plants).fiche_of("pothos_bureau") is POTHOS


def test_overrides_only_drops_what_equals_the_fiche():
    plant = _plant(
        lumiere="moyen, faible toléré",
        groupe="A",
        arrosage="arroser le lundi",
        saisonnalite="repos d'hiver",
        exigences=PlantRequirements(froid=13, air_sec=45),
        a_documenter=True,
    )
    kept = overrides_only(plant, POTHOS)
    assert kept.lumiere is None and kept.groupe is None and kept.saisonnalite is None
    assert kept.arrosage == "arroser le lundi"
    assert kept.exigences == PlantRequirements(air_sec=45)
    assert kept.a_documenter is False


def test_overrides_only_marks_an_ebauche():
    kept = overrides_only(_plant(espece="Planta inventa", lumiere="ombre"), None)
    assert kept.lumiere == "ombre"
    assert kept.a_documenter is True


# --- an Ébauche never gets species-level care (ADR 0008) -------------------

CALENDAR = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
NOW = datetime(2026, 5, 15, 9, 0, tzinfo=UTC)
EBAUCHE = Inventory([_plant(espece="Planta inventa")], fiches=[POTHOS]).plants[0]
ARROSEE = {"arrosage": ("2026-01-01T08:00:00+00:00", None), "engrais": ("2026-01-01T08:00:00+00:00", None)}


def test_ebauche_has_no_watering_or_feeding_dues():
    assert due_care(EBAUCHE, ARROSEE, CALENDAR, NOW).retards == ()
    assert care_schedule(EBAUCHE, ARROSEE, CALENDAR, NOW, date(2026, 5, 15), 7) == ()


def test_ebauche_gets_no_seasonal_guidance():
    inventory = Inventory([_plant(espece="Planta inventa")], fiches=[POTHOS])
    assert guidance_sollicitations(inventory, CALENDAR, NOW) == []


def test_ebauche_advice_context_forbids_species_advice():
    from agentjardinier.advice import plant_entry

    inventory = Inventory([_plant(espece="Planta inventa")], fiches=[POTHOS])
    entry = plant_entry(inventory.plants[0], inventory, {}, THRESHOLDS, {}, NOW)
    assert "None" not in entry
    assert "Espèce non documentée" in entry
