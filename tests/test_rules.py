"""Rules contract: pure mapping, French ids, boundaries (issue #6, arbitrage 2).

Zero network; representative values come from the M0 fixtures. The threshold
objects here are test data - the real values live in config/thresholds.yaml
and are never coded in the source (PRD F2).
"""

import json
from pathlib import Path

from agentjardinier.rules import (
    AIR_HUMIDE,
    AIR_SEC,
    CHAUD,
    FROID,
    STATE_LABELS,
    compute_room_states,
    measures_from_attributes,
)
from agentjardinier.thresholds import RoomThresholds

FIXTURES = Path(__file__).parent / "fixtures"
DEFAULTS = RoomThresholds(air_sec=40, air_humide=70, froid=15, chaud=30)


def _salon_attributes() -> dict:
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    return airzone[0]["attributes"]


def test_no_measure_means_no_state():
    room = compute_room_states("climate.salon", "Salon", None, None, None, DEFAULTS)
    assert room.states == frozenset()
    assert room.measured is False


def test_froid_boundaries():
    assert FROID in compute_room_states("e", "e", None, 14.9, None, DEFAULTS).states
    assert FROID not in compute_room_states("e", "e", None, 15.0, None, DEFAULTS).states


def test_chaud_boundaries():
    assert CHAUD in compute_room_states("e", "e", None, 30.1, None, DEFAULTS).states
    assert CHAUD not in compute_room_states("e", "e", None, 30.0, None, DEFAULTS).states


def test_air_sec_boundaries():
    assert AIR_SEC in compute_room_states("e", "e", None, None, 39.9, DEFAULTS).states
    assert AIR_SEC not in compute_room_states("e", "e", None, None, 40.0, DEFAULTS).states


def test_air_humide_boundaries():
    assert AIR_HUMIDE in compute_room_states("e", "e", None, None, 70.1, DEFAULTS).states
    assert AIR_HUMIDE not in compute_room_states("e", "e", None, None, 70.0, DEFAULTS).states


def test_combined_states_survive_the_winter_case():
    # Heating season: cold AND dry air simultaneously - the real multi-factor case.
    room = compute_room_states("e", "e", None, 14.0, 30.0, DEFAULTS)
    assert room.states == frozenset({FROID, AIR_SEC})


def test_in_zone_room_has_an_empty_set():
    room = compute_room_states("e", "e", None, 21.0, 50.0, DEFAULTS)
    assert room.states == frozenset()
    assert room.measured is True


def test_labels_are_the_ids_with_spaces():
    assert set(STATE_LABELS) == {AIR_SEC, AIR_HUMIDE, FROID, CHAUD}
    assert STATE_LABELS[AIR_SEC] == "air sec"
    assert STATE_LABELS[FROID] == "froid"


def test_measures_come_from_airzone_fixture_attributes():
    attributes = _salon_attributes()
    temperature, humidity = measures_from_attributes("heat", attributes)
    assert temperature == 21.4
    assert humidity == 48.0


def test_unavailable_entity_reports_no_measure():
    assert measures_from_attributes("unavailable", {}) == (None, None)
    assert measures_from_attributes("unknown", {}) == (None, None)


def test_non_numeric_attribute_is_not_guessed():
    assert measures_from_attributes("heat", {"current_temperature": "unknown"}) == (
        None,
        None,
    )
    assert measures_from_attributes("heat", {"current_humidity": True}) == (None, None)
