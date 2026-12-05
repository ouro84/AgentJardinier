"""Inventory loader + resolution: strict, self-carried, clear failures (issue #9).

Same discipline as test_thresholds.py; zero network, no clock in the logic.
"""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.inventory import (
    Inventory,
    Plant,
    PlantRequirements,
    load_inventory,
)
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import RoomThresholds, Thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]


def _plant(**overrides) -> dict:
    base = {
        "id": "plante_test",
        "nom": "Plante Test",
        "espece": "Epipremnum aureum",
        "piece": "climate.salon",
        "exigences": {"froid": 13},
        "lumiere": "moyen",
        "groupe": "A",
        "arrosage": "sec sur 2-3 cm",
        "saisonnalite": "repos hivernal",
    }
    base.update(overrides)
    return base


def _write(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "inventory.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def _inventory(**plant_overrides) -> Inventory:
    return Inventory([Plant(**{**{
        "id": "plante_test",
        "nom": "Plante Test",
        "espece": "Epipremnum aureum",
        "piece": "climate.salon",
        "exigences": PlantRequirements(froid=13),
        "lumiere": "moyen",
        "groupe": "A",
        "arrosage": "sec sur 2-3 cm",
        "saisonnalite": "repos hivernal",
    }, **plant_overrides})])


@pytest.fixture
def inventory_for_api():
    return _inventory()


# --- shipped config parity -------------------------------------------------


def test_shipped_inventory_is_valid_and_matches_the_arbitrated_list():
    inventory = load_inventory(REPO_ROOT / "config" / "inventory.yaml")
    assert {plant.id for plant in inventory.plants} == {
        "plante_bastien",
        "croton",
        "grand_pothos",
        "petit_pothos",
        "plante_zz",
        "kalanchoe",
    }
    assert all(plant.piece == "climate.salon" for plant in inventory.plants)
    assert all(plant.pot is None for plant in inventory.plants)  # optional, not filled
    assert inventory.resolve_nom("  kalanchoé ") == "Kalanchoé"


# --- loader failures --------------------------------------------------------


def test_missing_file_is_a_clear_boot_failure(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(tmp_path / "absent.yaml")
    assert "not found" in str(excinfo.value)


def test_invalid_yaml_is_a_clear_boot_failure(tmp_path):
    path = tmp_path / "inventory.yaml"
    path.write_text("plants: [unclosed", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(path)
    assert "not valid YAML" in str(excinfo.value)


def test_plants_list_is_required(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plant": []}))
    assert "'plants' list is required" in str(excinfo.value)


def test_empty_plants_list_is_a_boot_error(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": []}))
    assert "at least one plant" in str(excinfo.value)


def test_missing_required_field_is_a_boot_error(tmp_path):
    # Since ADR 0008 the descriptive fields are fiche overrides (optional);
    # the identity stays required.
    plant = _plant()
    del plant["piece"]
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "missing field 'piece'" in str(excinfo.value)


def test_unknown_field_is_a_boot_error(tmp_path):
    plant = _plant(couleur="vert")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "unknown fields" in str(excinfo.value)


def test_duplicate_id_is_a_boot_error(tmp_path):
    plants = [_plant(), _plant(id="plante_test", nom="Autre Nom")]
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": plants}))
    assert "duplicate plant id" in str(excinfo.value)


def test_duplicate_nom_case_insensitive_is_a_boot_error(tmp_path):
    plants = [_plant(), _plant(id="autre_plante", nom="plante TEST")]
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": plants}))
    assert "duplicate plant nom" in str(excinfo.value)


def test_id_must_be_a_snake_case_slug(tmp_path):
    plant = _plant(id="Plante Bastien")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "snake_case slug" in str(excinfo.value)


def test_unknown_piece_is_a_boot_error(tmp_path):
    plant = _plant(piece="climate.invente")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "unknown piece" in str(excinfo.value)
    assert "climate.invente" in str(excinfo.value)


def test_weather_entity_is_not_a_valid_piece(tmp_path):
    plant = _plant(piece="weather.forecast_maison")
    with pytest.raises(SystemExit):
        load_inventory(_write(tmp_path, {"plants": [plant]}))


def test_unknown_requirement_key_is_a_boot_error(tmp_path):
    plant = _plant(exigences={"luminosite": 1})
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "unknown keys" in str(excinfo.value)


def test_non_numeric_threshold_is_a_boot_error(tmp_path):
    plant = _plant(exigences={"froid": "treize"})
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "must be a number" in str(excinfo.value)


def test_crossed_pair_present_in_the_override_is_rejected(tmp_path):
    plant = _plant(exigences={"froid": 30, "chaud": 15})
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "froid must be below chaud" in str(excinfo.value)


def test_partial_pair_is_valid_and_checked_only_when_complete(tmp_path):
    # froid alone at an odd value inherits chaud from the room: valid.
    plant = _plant(exigences={"froid": 18})
    inventory = load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert inventory.plants[0].exigences.froid == 18
    # A complete crossed pair is rejected (covered above).


def test_optional_fields_and_marker_are_accepted(tmp_path):
    plant = _plant(
        pot="terre cuite 20 cm", note="offerte par Mamie", a_documenter=True
    )
    inventory = load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert inventory.plants[0].pot == "terre cuite 20 cm"
    assert inventory.plants[0].a_documenter is True


# --- identity fields (DA-redesign grilling Q13, 2026-11-22) ------------------


def test_identity_fields_are_optional_and_loaded_when_present(tmp_path):
    plant = _plant()  # none set: every identity field stays None
    inventory = load_inventory(_write(tmp_path, {"plants": [plant]}))
    bare = inventory.plants[0]
    assert bare.emplacement is None
    assert bare.pot_matiere is None
    assert bare.date_acquisition is None
    assert bare.substrat is None
    assert bare.humidite_cible is None

    plant = _plant(
        emplacement="près fenêtre est",
        pot_matiere="terracotta",
        date_acquisition="2024-03-15",
        substrat="terreau feuilles",
        humidite_cible=65,
    )
    inventory = load_inventory(_write(tmp_path, {"plants": [plant]}))
    filled = inventory.plants[0]
    assert filled.emplacement == "près fenêtre est"
    assert filled.pot_matiere == "terracotta"
    assert filled.date_acquisition == "2024-03-15"
    assert filled.substrat == "terreau feuilles"
    assert filled.humidite_cible == 65.0


def test_pot_matiere_is_a_closed_vocabulary(tmp_path):
    plant = _plant(pot_matiere="terre cuite")  # the French label is not a slug
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "pot_matiere must be one of" in str(excinfo.value)


def test_date_acquisition_must_be_an_iso_date(tmp_path):
    plant = _plant(date_acquisition="mars 2024")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "ISO date" in str(excinfo.value)


def test_humidite_cible_must_be_a_percent_number(tmp_path):
    for bad in ("65", 0, 101):
        plant = _plant(humidite_cible=bad)
        with pytest.raises(SystemExit) as excinfo:
            load_inventory(_write(tmp_path, {"plants": [plant]}))
        assert "humidite_cible" in str(excinfo.value)


def test_identity_fields_survive_the_write_round_trip(tmp_path):
    from agentjardinier.inventory_writer import serialize, inventory_from_yaml

    plant = _plant(
        emplacement="étagère bureau", pot_matiere="ceramique", humidite_cible=55
    )
    inventory = load_inventory(_write(tmp_path, {"plants": [plant]}))
    text = serialize(inventory.plants)
    reparsed = inventory_from_yaml(text).plants[0]
    assert reparsed.emplacement == "étagère bureau"
    assert reparsed.pot_matiere == "ceramique"
    assert reparsed.humidite_cible == 55.0


def test_a_documenter_must_be_a_boolean(tmp_path):
    plant = _plant(a_documenter="oui")
    with pytest.raises(SystemExit) as excinfo:
        load_inventory(_write(tmp_path, {"plants": [plant]}))
    assert "'a_documenter' must be a boolean" in str(excinfo.value)


# --- precedence resolution ---------------------------------------------------


def _thresholds() -> Thresholds:
    return Thresholds(
        defaults=RoomThresholds(air_sec=40, air_humide=70, froid=15, chaud=30),
        overrides={
            "climate.salon": RoomThresholds(
                air_sec=45, air_humide=70, froid=17, chaud=30
            )
        },
    )


def test_precedence_is_species_over_room_over_defaults_key_by_key():
    plant = _inventory(exigences=PlantRequirements(froid=12, air_sec=25)).plants[0]
    inventory = Inventory([plant])
    resolved = inventory.resolved_thresholds(plant, _thresholds())
    # Species keys win over the room override.
    assert (resolved.froid, resolved.air_sec) == (12, 25)
    # Missing keys inherit the room override (not the defaults).
    assert (resolved.air_humide, resolved.chaud) == (70, 30)


def test_full_inheritance_resolves_to_the_room_thresholds():
    plant = _inventory(exigences=PlantRequirements()).plants[0]
    inventory = Inventory([plant])
    resolved = inventory.resolved_thresholds(plant, _thresholds())
    assert resolved == _thresholds().for_entity("climate.salon")


# --- declaration canonicalization --------------------------------------------


def test_resolve_nom_is_exact_case_insensitive_and_trimmed():
    inventory = Inventory(
        [_inventory(nom="Grand Pothos").plants[0]]
    )
    assert inventory.resolve_nom("GRAND POTHOS") == "Grand Pothos"
    assert inventory.resolve_nom("  grand pothos ") == "Grand Pothos"
    assert inventory.resolve_nom("le pothos") == "le pothos"  # no substring match
    assert inventory.resolve_nom("plante inconnue") == "plante inconnue"


# --- /health indicator --------------------------------------------------------


@pytest.fixture
def api_client(clean_env, inventory_for_api):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    app = create_app(settings, RuntimeStatus(), inventory=inventory_for_api)
    return TestClient(app)


@pytest.fixture
def api_client_without_inventory(clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    app = create_app(settings, RuntimeStatus())
    return TestClient(app)


def test_health_reports_the_loaded_inventory(api_client):
    body = api_client.get("/health").json()
    assert body["inventory"] == "loaded"


def test_health_reports_unknown_inventory_when_absent(api_client_without_inventory):
    body = api_client_without_inventory.get("/health").json()
    assert body["inventory"] == "unknown"


def test_resolve_nom_accepts_the_plant_id():
    inventory = _inventory(id="plante_bastien", nom="plante Bastien")
    assert inventory.resolve_nom("plante_bastien") == "plante Bastien"
    assert inventory.resolve_nom("  PLANTE_BASTIEN ") == "plante Bastien"
