"""Outdoor plants in the Inventory (ADR 0014, M6): zone, mode, hivernage,
piece_hiver, arrosage_exterieur, fragile_vent - validation, round trip and the
States an outdoor plant gets from the weather Source plus its Zone offset."""

import pytest
import yaml

from agentjardinier import rooms
from agentjardinier.inventory import Inventory, Plant, PlantRequirements, inventory_from_yaml
from agentjardinier.inventory_writer import serialize
from agentjardinier.rooms import Room, RoomRegistry, Zone, latest_with_estimates, plant_row
from agentjardinier.rules import compute_room_states, measures_from_attributes
from agentjardinier.thresholds import RoomThresholds, Thresholds


@pytest.fixture(autouse=True)
def _garden():
    rooms.configure(
        RoomRegistry(
            rooms=(
                Room("cuisine", "Cuisine", 10.0, 10.0),
                Room(
                    "jardin",
                    "Jardin",
                    exterieur=True,
                    zones=(
                        Zone("terrasse", "Terrasse", "plein sud", "abrite", 2.0),
                        Zone("massif", "Massif nord"),
                    ),
                ),
                Room("potager", "Potager", exterieur=True, zones=(Zone("buttes", "Buttes"),)),
            )
        )
    )
    yield
    rooms.configure(rooms.EMPTY)


def _raw(**overrides) -> dict:
    base = {
        "id": "olivier",
        "nom": "Olivier",
        "espece": "Olea europaea",
        "piece": "jardin",
        "zone": "terrasse",
        "mode": "pot",
        "hivernage": "rentrer",
        "piece_hiver": "cuisine",
        "arrosage_exterieur": "tolère la sécheresse",
        "fragile_vent": True,
    }
    base.update(overrides)
    return base


def _load(**overrides) -> Plant:
    text = yaml.safe_dump({"plants": [_raw(**overrides)]})
    return inventory_from_yaml(text).plants[0]


def _drop(*keys) -> dict:
    raw = _raw()
    for key in keys:
        raw.pop(key)
    return raw


def test_a_complete_outdoor_plant_loads():
    plant = _load()
    assert (plant.piece, plant.zone, plant.mode) == ("jardin", "terrasse", "pot")
    assert (plant.hivernage, plant.piece_hiver) == ("rentrer", "cuisine")
    assert plant.arrosage_exterieur == "tolère la sécheresse"
    assert plant.fragile_vent is True


def test_outdoor_fields_default_to_absent_and_not_fragile():
    text = yaml.safe_dump({"plants": [_drop("mode", "hivernage", "piece_hiver", "arrosage_exterieur", "fragile_vent")]})
    plant = inventory_from_yaml(text).plants[0]
    assert plant.mode is None and plant.hivernage is None and plant.piece_hiver is None
    assert plant.arrosage_exterieur is None and plant.fragile_vent is False


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"zone": None}, "needs a 'zone'"),
        ({"zone": "inconnue"}, "unknown zone"),
        ({"zone": "buttes"}, "unknown zone"),  # a zone of another outdoor room
        ({"mode": "serre"}, "mode must be one of"),
        ({"hivernage": "garder"}, "hivernage must be one of"),
        ({"fragile_vent": "oui"}, "'fragile_vent' must be a boolean"),
        ({"piece_hiver": None}, "needs a 'piece_hiver'"),
        ({"hivernage": "proteger"}, "only goes with hivernage 'rentrer'"),
        ({"piece_hiver": "jardin"}, "must be an indoor room"),
        ({"piece_hiver": "salle_inconnue"}, "must be an indoor room"),
    ],
)
def test_invalid_outdoor_fields_are_rejected(overrides, message):
    with pytest.raises(ValueError, match=message):
        _load(**overrides)


def test_an_indoor_plant_cannot_carry_a_zone():
    raw = {"id": "pothos", "nom": "Pothos", "espece": "Epipremnum aureum", "piece": "cuisine", "zone": "terrasse"}
    with pytest.raises(ValueError, match="'zone' only applies to a plant of an outdoor room"):
        inventory_from_yaml(yaml.safe_dump({"plants": [raw]}))


def test_a_plant_brought_in_keeps_what_is_its_own():
    # A pot that spends the winter in the kitchen keeps its mode, hivernage and
    # wind fragility: they come back with it in spring (ADR 0014, movement).
    raw = _raw(piece="cuisine", zone=None)
    plant = inventory_from_yaml(yaml.safe_dump({"plants": [raw]})).plants[0]
    assert plant.piece == "cuisine" and plant.zone is None
    assert (plant.mode, plant.hivernage, plant.fragile_vent) == ("pot", "rentrer", True)


def test_an_indoor_plant_without_outdoor_fields_is_unchanged():
    raw = {"id": "pothos", "nom": "Pothos", "espece": "Epipremnum aureum", "piece": "cuisine"}
    plant = inventory_from_yaml(yaml.safe_dump({"plants": [raw]})).plants[0]
    assert plant.zone is None and plant.fragile_vent is False


def test_hivernage_proteger_and_dehors_need_no_winter_room():
    for hivernage in ("proteger", "dehors"):
        plant = _load(hivernage=hivernage, piece_hiver=None)
        assert plant.hivernage == hivernage and plant.piece_hiver is None


def test_outdoor_fields_survive_the_write_round_trip():
    original = _load()
    text = serialize([original])
    again = inventory_from_yaml(text).plants[0]
    for key in ("zone", "mode", "hivernage", "piece_hiver", "arrosage_exterieur", "fragile_vent"):
        assert getattr(again, key) == getattr(original, key)


def test_defaults_are_not_written_back_for_an_indoor_plant():
    raw = {"id": "pothos", "nom": "Pothos", "espece": "Epipremnum aureum", "piece": "cuisine"}
    plant = inventory_from_yaml(yaml.safe_dump({"plants": [raw]})).plants[0]
    written = yaml.safe_load(serialize([plant]))["plants"][0]
    assert not {"zone", "mode", "hivernage", "piece_hiver", "arrosage_exterieur", "fragile_vent"} & set(written)


# --- States of an outdoor plant -----------------------------------------------


def _thresholds() -> Thresholds:
    return Thresholds(
        defaults=RoomThresholds(air_sec=40, air_humide=70, froid=15, chaud=30),
        overrides={},
    )


def _states(plant: Plant, weather_temperature: float, humidity: float = 99.0):
    latest = latest_with_estimates(
        {
            "weather.forecast_maison": (
                "2026-12-08T10:00:00Z",
                "cloudy",
                {"temperature": weather_temperature, "humidity": humidity},
            )
        }
    )
    row = plant_row(latest, plant)
    temperature, hum = measures_from_attributes(row[1], row[2])
    inventory = Inventory([plant])
    return compute_room_states(
        plant.piece, plant.nom, row[0], temperature, hum, inventory.resolved_thresholds(plant, _thresholds())
    )


def test_an_outdoor_plant_is_cold_by_its_species_threshold_not_the_room_default():
    plant = Plant(
        id="olivier", nom="Olivier", espece="Olea europaea", piece="jardin",
        zone="massif", exigences=PlantRequirements(froid=-8.0),
    )
    assert "froid" not in _states(plant, -5.0).states  # hardy to -8
    assert "froid" in _states(plant, -9.0).states


def test_outdoor_humidity_never_makes_a_state():
    plant = Plant(
        id="olivier", nom="Olivier", espece="Olea europaea", piece="jardin",
        zone="massif", exigences=PlantRequirements(froid=-8.0, chaud=40.0),
    )
    states = _states(plant, 10.0, humidity=100.0).states
    assert not {"air_sec", "air_humide"} & states


def test_the_zone_offset_shifts_the_temperature_the_plant_sees():
    # Weather 0 C, sheltered terrace +2 C: a plant fragile below 1 C is fine
    # there but cold in the open massif at the same weather.
    sheltered = Plant(
        id="citronnier", nom="Citronnier", espece="Citrus limon", piece="jardin",
        zone="terrasse", exigences=PlantRequirements(froid=1.0, chaud=40.0),
    )
    open_air = Plant(
        id="citronnier2", nom="Citronnier 2", espece="Citrus limon", piece="jardin",
        zone="massif", exigences=PlantRequirements(froid=1.0, chaud=40.0),
    )
    assert "froid" not in _states(sheltered, 0.0).states
    assert "froid" in _states(open_air, 0.0).states
