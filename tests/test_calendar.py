"""Calendar loader: strict, data-only, clear boot failures (issue #26)."""

from pathlib import Path

import pytest
import yaml

from agentjardinier.calendar import load_calendar

REPO_ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "saisons": {
        "croissance": [4, 5, 6, 7, 8, 9],
        "transition": [10],
        "repos": [11, 12, 1, 2, 3],
    },
    "fenetres": {
        "rempotage": {"defaut": [3, 4, 5], "exceptions": {}},
        "taille": {"defaut": [3, 4], "exceptions": {}},
        "bouturage": {"defaut": [4, 5, 6], "exceptions": {}},
    },
    "engrais": {
        "fenetre": [4, 5, 6, 7, 8, 9],
        "frequence_jours": {"A": 30, "B": 30, "C": 150, "D": 15, "E": 30},
        "fragile": True,
    },
    "arrosage": {
        "frequence_jours": {
            "croissance": {"A": 7, "B": 7, "C": 14, "D": 7, "E": 5},
            "repos": {"A": 14, "B": 10, "C": 30, "D": 10, "E": 10},
        },
        "fragile": True,
    },
}


def _write(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "calendar.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def test_shipped_config_is_valid_and_lookups_match_the_knowledge():
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    # Saisons: § 2 (croissance avr-sept, transition oct, repos nov-mars).
    assert calendar.saison_for(7) == "croissance"
    assert calendar.saison_for(10) == "transition"
    assert calendar.saison_for(11) == "repos"
    assert calendar.saison_for(1) == "repos"
    # Arrosage: groupe C quasi-sec en repos (§ 3), réduction dès octobre.
    assert calendar.arrosage_jours("C", 11) == 30
    assert calendar.arrosage_jours("C", 10) == 30  # transition -> repos
    assert calendar.arrosage_jours("A", 7) == 7
    # Engrais: fenêtre avr-sept, famille C 1-2×/an (§ 1.3).
    assert calendar.engrais_ouvert(7)
    assert not calendar.engrais_ouvert(11)
    assert calendar.engrais_jours("C") == 150


def test_missing_file_is_a_clear_boot_failure(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(tmp_path / "absent.yaml")
    assert "not found" in str(excinfo.value)


def test_invalid_yaml_is_a_clear_boot_failure(tmp_path):
    path = tmp_path / "calendar.yaml"
    path.write_text("saisons: [unclosed", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(path)
    assert "not valid YAML" in str(excinfo.value)


def test_unknown_top_level_key_is_a_boot_error(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(_write(tmp_path, {**VALID, "fenetres_bis": {}}))
    assert "unknown top-level keys" in str(excinfo.value)


def test_unknown_fenetre_action_is_a_boot_error(tmp_path):
    payload = {
        **VALID,
        "fenetres": {**VALID["fenetres"], "greffage": {"defaut": [5]}},
    }
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(_write(tmp_path, payload))
    assert "unknown actions" in str(excinfo.value)


def test_invalid_month_is_a_boot_error(tmp_path):
    payload = {
        **VALID,
        "fenetres": {**VALID["fenetres"], "rempotage": {"defaut": [13]}},
    }
    with pytest.raises(SystemExit):
        load_calendar(_write(tmp_path, payload))


def test_saisons_must_partition_the_year(tmp_path):
    overlap = {
        **VALID,
        "saisons": {
            "croissance": [4, 5, 6, 7, 8, 9, 10],
            "transition": [10],
            "repos": [11, 12, 1, 2, 3],
        },
    }
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(_write(tmp_path, overlap))
    assert "several saisons" in str(excinfo.value)
    hole = {
        **VALID,
        "saisons": {
            "croissance": [4, 5, 6, 7, 8, 9],
            "transition": [10],
            "repos": [11, 12, 1, 2],
        },
    }
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(_write(tmp_path, hole))
    assert "exactly the months 1-12" in str(excinfo.value)


def test_missing_frequency_group_is_a_boot_error(tmp_path):
    payload = {
        **VALID,
        "arrosage": {
            **VALID["arrosage"],
            "frequence_jours": {
                "croissance": {"A": 7, "B": 7, "C": 14, "D": 7},  # E missing
                "repos": {"A": 14, "B": 10, "C": 30, "D": 10, "E": 10},
            },
        },
    }
    with pytest.raises(SystemExit) as excinfo:
        load_calendar(_write(tmp_path, payload))
    assert "missing groups" in str(excinfo.value)


def test_non_positive_frequency_is_a_boot_error(tmp_path):
    payload = {
        **VALID,
        "arrosage": {
            **VALID["arrosage"],
            "frequence_jours": {
                "croissance": {"A": 0, "B": 7, "C": 14, "D": 7, "E": 5},
                "repos": {"A": 14, "B": 10, "C": 30, "D": 10, "E": 10},
            },
        },
    }
    with pytest.raises(SystemExit):
        load_calendar(_write(tmp_path, payload))


def test_window_exceptions_resolve_by_species():
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    bouturage = calendar.fenetres["bouturage"]
    # Pothos roots all year (NC), monstera follows the default window.
    assert bouturage.is_open("Epipremnum aureum", 1)
    assert not bouturage.is_open("Monstera deliciosa", 1)
    assert bouturage.months_for("Hedera helix") == (8, 9)
    # Fragile markers live on the frequency blocks (§ 3.2.3) and the
    # bouturage window (§ 3.2.6), not on the well-sourced rempotage one.
    assert calendar.fenetres["bouturage"].fragile
    assert not calendar.fenetres["rempotage"].fragile
