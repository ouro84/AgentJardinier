"""Rooms registry: loading, validation and the estimated climate of rooms
without a thermostat (inverse-distance weighting + window orientation)."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from agentjardinier import rooms
from agentjardinier.rooms import (
    Room,
    RoomModel,
    RoomRegistry,
    Zone,
    latest_with_estimates,
    load_rooms,
)


def _reading(temperature, humidity, horodatage="2026-12-08T10:00:00Z"):
    return (
        horodatage,
        "heat",
        {"current_temperature": temperature, "current_humidity": humidity},
    )


def _registry(alpha=0.0, power=2.0):
    return RoomRegistry(
        rooms=(
            Room("climate.salon", "Salon", 0.0, 0.0, (45.0,)),
            Room("climate.bureau", "Bureau", 100.0, 0.0, ()),
            Room("cuisine", "Cuisine", 50.0, 0.0, ()),
            Room("cellier", "Cellier", 25.0, 0.0, (225.0,)),
        ),
        model=RoomModel(puissance=power, soleil_degc=alpha),
    )


@pytest.fixture(autouse=True)
def _reset_registry():
    yield
    rooms.configure(rooms.EMPTY)


def test_equidistant_room_gets_the_mean_of_the_sensors():
    rooms.configure(_registry())
    latest = {
        "climate.salon": _reading(20.0, 40.0),
        "climate.bureau": _reading(22.0, 50.0),
    }
    row = latest_with_estimates(latest)["cuisine"]
    attrs = row[2]
    assert attrs["current_temperature"] == pytest.approx(21.0)
    assert attrs["current_humidity"] == pytest.approx(45.0)
    assert attrs["estimee"] is True


def test_closer_sensor_weighs_more():
    rooms.configure(_registry())
    latest = {
        "climate.salon": _reading(20.0, 40.0),
        "climate.bureau": _reading(24.0, 60.0),
    }
    attrs = latest_with_estimates(latest)["cellier"][2]
    assert 20.0 < attrs["current_temperature"] < 21.0  # nearer the salon


def test_measured_rooms_are_never_overwritten():
    rooms.configure(_registry())
    latest = {
        "climate.salon": _reading(20.0, 40.0),
        "climate.bureau": _reading(22.0, 50.0),
    }
    out = latest_with_estimates(latest)
    assert out["climate.salon"] == latest["climate.salon"]
    assert "estimee" not in out["climate.salon"][2]


def test_no_sensor_reading_means_no_estimate():
    rooms.configure(_registry())
    latest = {"climate.salon": ("t", "unavailable", {})}
    assert "cuisine" not in latest_with_estimates(latest)


def test_empty_registry_changes_nothing():
    latest = {"climate.salon": _reading(20.0, 40.0)}
    assert latest_with_estimates(latest) == latest


def test_sunny_window_warms_the_room_against_its_neighbours():
    # Sun in the north-east, 45 deg up, clear sky; the cellier has a SW window
    # (no sun) and the salon a NE window (sun): the salon-side weighting
    # makes the cellier cooler than plain IDW.
    rooms.configure(_registry(alpha=2.0))
    latest = {
        "climate.salon": _reading(21.0, 40.0),
        "climate.bureau": _reading(21.0, 40.0),
        "sun.sun": ("t", "above_horizon", {"azimuth": 45.0, "elevation": 45.0}),
        "weather.forecast_maison": ("t", "sunny", {"cloud_coverage": 0}),
    }
    cellier = latest_with_estimates(latest)["cellier"][2]["current_temperature"]
    assert cellier < 21.0


def test_orientation_is_inert_at_night_or_with_alpha_zero():
    sun_up = {"azimuth": 45.0, "elevation": 45.0}
    base = {
        "climate.salon": _reading(21.0, 40.0),
        "climate.bureau": _reading(21.0, 40.0),
    }
    rooms.configure(_registry(alpha=0.0))
    latest = {**base, "sun.sun": ("t", "above_horizon", sun_up)}
    assert latest_with_estimates(latest)["cellier"][2][
        "current_temperature"
    ] == pytest.approx(21.0)
    rooms.configure(_registry(alpha=2.0))
    night = {**base, "sun.sun": ("t", "below_horizon", {"azimuth": 10.0, "elevation": -20.0})}
    assert latest_with_estimates(night)["cellier"][2][
        "current_temperature"
    ] == pytest.approx(21.0)


def test_clouds_dampen_the_orientation_term():
    rooms.configure(_registry(alpha=2.0))
    base = {
        "climate.salon": _reading(21.0, 40.0),
        "climate.bureau": _reading(21.0, 40.0),
        "sun.sun": ("t", "above_horizon", {"azimuth": 45.0, "elevation": 45.0}),
    }
    clear = {**base, "weather.forecast_maison": ("t", "sunny", {"cloud_coverage": 0})}
    overcast = {**base, "weather.forecast_maison": ("t", "cloudy", {"cloud_coverage": 100})}
    gap_clear = 21.0 - latest_with_estimates(clear)["cellier"][2]["current_temperature"]
    gap_overcast = 21.0 - latest_with_estimates(overcast)["cellier"][2]["current_temperature"]
    assert 0 < gap_overcast < gap_clear


def test_known_room_ids_and_labels():
    rooms.configure(_registry())
    assert "cuisine" in rooms.known_room_ids()
    assert "climate.salon" in rooms.known_room_ids()
    assert rooms.is_estimated("cuisine") and not rooms.is_estimated("climate.salon")
    assert rooms.room_label("cuisine") == "Cuisine"
    assert rooms.room_label("climate.salon") == "Salon"  # registry or SOURCES
    assert rooms.room_label("inconnue") == "inconnue"


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "rooms.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_rooms_reads_a_valid_file(tmp_path):
    path = _write(
        tmp_path,
        """
modele:
  puissance: 2
  soleil_degc: 1.5
pieces:
  - {id: climate.salon, label: Salon, x: 622, y: 358, fenetres: [45, 135]}
  - {id: cuisine, label: Cuisine, x: 1060, y: 290, fenetres: [135, 225]}
""",
    )
    registry = load_rooms(path)
    assert [r.id for r in registry.rooms] == ["climate.salon", "cuisine"]
    assert registry.model.soleil_degc == 1.5
    assert registry.rooms[1].fenetres == (135.0, 225.0)


def test_load_rooms_missing_file_gives_an_empty_registry(tmp_path):
    assert load_rooms(tmp_path / "absent.yaml") == rooms.EMPTY


@pytest.mark.parametrize(
    "body",
    [
        "pieces:\n  - {id: cuisine, label: Cuisine, x: 1}\n",  # y missing
        "pieces:\n  - {id: cuisine, label: C, x: 1, y: 1}\n  - {id: cuisine, label: D, x: 2, y: 2}\n",
        "pieces:\n  - {id: climate.inconnu, label: X, x: 1, y: 1}\n",  # not measured
        "pieces:\n  - {id: cuisine, label: C, x: 1, y: 1, fenetres: [400]}\n",
        "pieces:\n  - {id: Cuisine!, label: C, x: 1, y: 1}\n",
        "modele:\n  puissance: 0\npieces: []\n",
    ],
)
def test_load_rooms_rejects_invalid_files(tmp_path, body):
    with pytest.raises(SystemExit):
        load_rooms(_write(tmp_path, body))


# --- Outdoor rooms and zones (ADR 0014) ---------------------------------------


def _outdoor_registry():
    return RoomRegistry(
        rooms=(
            Room("climate.salon", "Salon", 0.0, 0.0, (45.0,)),
            Room(
                "jardin",
                "Jardin",
                exterieur=True,
                zones=(
                    Zone("terrasse", "Terrasse", "plein sud", "abrite", 2.0),
                    Zone("fond_jardin", "Fond du jardin"),
                    Zone("auvent", "Auvent", None, "sous_abri"),
                ),
            ),
        ),
    )


def _weather(temperature, state="sunny"):
    return (
        "2026-12-08T10:00:00Z",
        state,
        {"temperature": temperature, "humidity": 85.0},
    )


def _outdoor_file(tmp_path: Path, pieces: str) -> Path:
    path = tmp_path / "rooms.yaml"
    path.write_text("pieces:\n" + pieces, encoding="utf-8")
    return path


def test_outdoor_room_climate_is_the_weather_temperature_without_humidity():
    rooms.configure(_outdoor_registry())
    out = latest_with_estimates({"weather.forecast_maison": _weather(3.5)})
    horodatage, state, attributes = out["jardin"]
    assert horodatage == "2026-12-08T10:00:00Z"
    assert state == "outdoor"
    assert attributes["current_temperature"] == 3.5
    assert attributes["current_humidity"] is None  # never a State outdoors
    assert attributes["exterieure"] is True


@pytest.mark.parametrize(
    "weather",
    [
        None,
        ("t", "unavailable", {}),
        ("t", "unknown", {"temperature": 4.0}),
        ("t", "sunny", {"temperature": "n/a"}),
        ("t", "sunny", {"temperature": True}),
        ("t", "sunny", {}),
    ],
)
def test_outdoor_room_without_a_usable_weather_reading_has_no_row(weather):
    rooms.configure(_outdoor_registry())
    latest = {} if weather is None else {"weather.forecast_maison": weather}
    assert "jardin" not in latest_with_estimates(latest)


def test_outdoor_room_is_neither_estimated_nor_part_of_the_idw():
    rooms.configure(_outdoor_registry())
    assert not rooms.is_estimated("jardin")
    assert rooms.is_outdoor("jardin") and not rooms.is_outdoor("climate.salon")
    assert rooms.estimated_rooms() == ()
    assert [r.id for r in rooms.outdoor_rooms()] == ["jardin"]
    assert "jardin" in rooms.known_room_ids()
    # The salon reading is untouched and no estimate row appears for the garden.
    latest = {
        "climate.salon": _reading(20.0, 40.0),
        "weather.forecast_maison": _weather(1.0),
    }
    out = latest_with_estimates(latest)
    assert out["climate.salon"] == latest["climate.salon"]
    assert "estimee" not in out["jardin"][2]


def test_zone_lookup():
    rooms.configure(_outdoor_registry())
    room, zone = rooms.zone_by_id("terrasse")
    assert room.id == "jardin" and zone.abri == "abrite"
    assert rooms.zone_by_id("inconnue") is None
    assert rooms.zone_by_id(None) is None


def test_plant_row_adds_the_zone_offset_to_the_temperature():
    rooms.configure(_outdoor_registry())
    latest = latest_with_estimates({"weather.forecast_maison": _weather(1.04)})
    terrasse = SimpleNamespace(piece="jardin", zone="terrasse")
    fond = SimpleNamespace(piece="jardin", zone="fond_jardin")
    assert rooms.plant_row(latest, terrasse)[2]["current_temperature"] == 3.0
    assert rooms.plant_row(latest, fond) == latest["jardin"]  # offset 0
    # The shared row is never mutated by a plant's offset.
    assert latest["jardin"][2]["current_temperature"] == 1.04


def test_plant_row_without_a_zone_or_a_row_is_neutral():
    rooms.configure(_outdoor_registry())
    latest = {"climate.salon": _reading(20.0, 40.0)}
    indoor = SimpleNamespace(piece="climate.salon", zone=None)
    assert rooms.plant_row(latest, indoor) == latest["climate.salon"]
    assert rooms.plant_row(latest, SimpleNamespace(piece="jardin", zone="terrasse")) is None
    legacy = SimpleNamespace(piece="climate.salon")  # no zone attribute at all
    assert rooms.plant_row(latest, legacy) == latest["climate.salon"]


def test_load_outdoor_room_with_zones(tmp_path):
    path = _outdoor_file(
        tmp_path,
        "  - {id: climate.salon, label: Salon, x: 1, y: 2}\n"
        "  - id: jardin\n"
        "    label: Jardin\n"
        "    exterieur: true\n"
        "    zones:\n"
        "      - {id: terrasse, label: Terrasse, exposition: plein sud, abri: abrite, decalage_degc: 2}\n"
        "      - {id: massif, label: Massif nord}\n",
    )
    registry = load_rooms(path)
    jardin = registry.rooms[1]
    assert jardin.exterieur and jardin.x is None and jardin.y is None
    assert jardin.zones[0] == Zone("terrasse", "Terrasse", "plein sud", "abrite", 2.0)
    assert jardin.zones[1].abri == "decouvert" and jardin.zones[1].decalage_degc == 0.0


@pytest.mark.parametrize(
    ("block", "message"),
    [
        ("  - {id: jardin, label: J, exterieur: true, x: 1, y: 2}\n", "outdoor room has no"),
        ("  - {id: jardin, label: J, exterieur: true, fenetres: [90]}\n", "fenetres"),
        ("  - {id: climate.jardin, label: J, exterieur: true}\n", "snake_case"),
        ("  - {id: Jardin, label: J, exterieur: true}\n", "snake_case"),
        ("  - {id: jardin, label: J, exterieur: yes_no}\n", "boolean"),
        ("  - {id: cuisine, label: C, x: 1, y: 1, zones: []}\n", "only an outdoor room"),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: Z1, label: Z}]}\n",
            "snake_case",
        ),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: z, label: Z, abri: dehors}]}\n",
            "abri",
        ),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: z, label: Z, decalage_degc: chaud}]}\n",
            "decalage_degc",
        ),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: z, label: Z, vent: 1}]}\n",
            "unknown fields",
        ),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: z, label: Z}, {id: z, label: Y}]}\n",
            "duplicate zone id",
        ),
        (
            "  - {id: jardin, label: J, exterieur: true, zones: [{id: jardin, label: Z}]}\n",
            "must not equal a room id",
        ),
    ],
)
def test_invalid_outdoor_rooms_stop_the_boot(tmp_path, block, message):
    with pytest.raises(SystemExit, match=message):
        load_rooms(_outdoor_file(tmp_path, block))
