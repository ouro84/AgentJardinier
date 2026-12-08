"""Rooms registry: loading, validation and the estimated climate of rooms
without a thermostat (inverse-distance weighting + window orientation)."""

from pathlib import Path

import pytest

from agentjardinier import rooms
from agentjardinier.rooms import (
    Room,
    RoomModel,
    RoomRegistry,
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
