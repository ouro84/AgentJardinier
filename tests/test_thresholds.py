"""Thresholds loader: strict, data-only, clear boot failures (issue #6, arbitrage 1)."""

from pathlib import Path

import pytest
import yaml

from agentjardinier.sources import SOURCE_ENTITY_IDS
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "defaults": {"air_sec": 40, "air_humide": 70, "froid": 15, "chaud": 30},
    "rooms": {},
}


def _write(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "thresholds.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def test_shipped_config_is_valid_and_resolves_every_registry_room():
    thresholds = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")
    assert thresholds.for_entity("climate.salon").air_sec == 40
    assert thresholds.for_entity("climate.salon").chaud == 30
    for entity_id in SOURCE_ENTITY_IDS:
        assert thresholds.for_entity(entity_id) is not None


def test_missing_file_is_a_clear_boot_failure(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_thresholds(tmp_path / "absent.yaml")
    assert "not found" in str(excinfo.value)


def test_invalid_yaml_is_a_clear_boot_failure(tmp_path):
    path = tmp_path / "thresholds.yaml"
    path.write_text("defaults: [unclosed", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        load_thresholds(path)
    assert "not valid YAML" in str(excinfo.value)


def test_partial_room_override_inherits_defaults(tmp_path):
    payload = {**VALID, "rooms": {"climate.ch_bastien": {"froid": 17}}}
    thresholds = load_thresholds(_write(tmp_path, payload))
    bastien = thresholds.for_entity("climate.ch_bastien")
    assert (bastien.froid, bastien.air_sec, bastien.air_humide, bastien.chaud) == (
        17,
        40,
        70,
        30,
    )
    assert thresholds.for_entity("climate.salon").froid == 15


def test_unknown_room_key_is_a_boot_error(tmp_path):
    payload = {**VALID, "rooms": {"climate.invente": {"froid": 17}}}
    with pytest.raises(SystemExit) as excinfo:
        load_thresholds(_write(tmp_path, payload))
    assert "unknown room" in str(excinfo.value)
    assert "climate.invente" in str(excinfo.value)


def test_threshold_ordering_is_validated(tmp_path):
    crossed_humidity = {
        "defaults": {"air_sec": 80, "air_humide": 70, "froid": 15, "chaud": 30}
    }
    with pytest.raises(SystemExit) as excinfo:
        load_thresholds(_write(tmp_path, crossed_humidity))
    assert "air_sec must be below air_humide" in str(excinfo.value)


def test_crossed_temperature_thresholds_are_rejected(tmp_path):
    payload = {"defaults": {"air_sec": 40, "air_humide": 70, "froid": 30, "chaud": 15}}
    with pytest.raises(SystemExit):
        load_thresholds(_write(tmp_path, payload))


def test_missing_defaults_key_is_a_boot_error(tmp_path):
    with pytest.raises(SystemExit):
        load_thresholds(_write(tmp_path, {"rooms": {}}))


def test_non_numeric_threshold_is_a_boot_error(tmp_path):
    payload = {
        "defaults": {"air_sec": 40, "air_humide": 70, "froid": "quinze", "chaud": 30}
    }
    with pytest.raises(SystemExit):
        load_thresholds(_write(tmp_path, payload))


# --- Optional meteo / lumiere sections (ADR 0010 as amended, issue #22) ---


def test_meteo_and_lumiere_default_when_absent(tmp_path):
    thresholds = load_thresholds(_write(tmp_path, VALID))
    assert (thresholds.meteo.gel, thresholds.meteo.canicule) == (0.0, 32.0)
    assert thresholds.lumiere.part_jour_eclairee_min == 0.5


def test_meteo_and_lumiere_read_from_data(tmp_path):
    payload = {
        **VALID,
        "meteo": {"gel": -1, "canicule": 30},
        "lumiere": {"part_jour_eclairee_min": 0.4},
    }
    thresholds = load_thresholds(_write(tmp_path, payload))
    assert (thresholds.meteo.gel, thresholds.meteo.canicule) == (-1.0, 30.0)
    assert thresholds.lumiere.part_jour_eclairee_min == 0.4


def test_shipped_config_declares_the_meteo_and_lumiere_defaults():
    thresholds = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")
    assert (thresholds.meteo.gel, thresholds.meteo.canicule) == (0.0, 32.0)
    assert thresholds.lumiere.part_jour_eclairee_min == 0.5


@pytest.mark.parametrize(
    "extra",
    [
        {"meteo": {"gel": 30, "canicule": 30}},
        {"meteo": {"gel": "froid"}},
        {"meteo": []},
        {"lumiere": {"part_jour_eclairee_min": 0}},
        {"lumiere": {"part_jour_eclairee_min": 1.5}},
    ],
)
def test_invalid_meteo_or_lumiere_is_a_clear_boot_failure(tmp_path, extra):
    with pytest.raises(SystemExit):
        load_thresholds(_write(tmp_path, {**VALID, **extra}))
