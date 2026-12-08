"""Outdoor plants: thresholds, forecast States, pushes and the LLM lines
(ADR 0014, ADR 0015). Zero network, a real SQLite store on tmp_path."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from agentjardinier import rooms
from agentjardinier.advice import _outdoor_lines
from agentjardinier.alerts import (
    alerts_payload,
    pending_sollicitations,
    prevision_sollicitations,
)
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.forecast import summarize
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.outdoor import forecast_states
from agentjardinier.rooms import Room, RoomRegistry, Zone, latest_with_estimates
from agentjardinier.sources import FORECAST_ENTITY
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 8, 14, 20, tzinfo=UTC)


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
            )
        )
    )
    yield
    rooms.configure(rooms.EMPTY)


def _thresholds(**meteo):
    path = REPO_ROOT / "config" / "thresholds.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["meteo"] = {**raw["meteo"], **meteo}
    return raw


def _load(tmp_path, **meteo):
    path = tmp_path / "thresholds.yaml"
    path.write_text(yaml.safe_dump(_thresholds(**meteo)), encoding="utf-8")
    return load_thresholds(path)


def _plant(**overrides) -> Plant:
    base = dict(
        id="olivier",
        nom="Olivier",
        espece="Olea europaea",
        piece="jardin",
        zone="massif",
        mode="pot",
        hivernage="rentrer",
        piece_hiver="cuisine",
        exigences=PlantRequirements(froid=-2.0),
        groupe="C",
    )
    base.update(overrides)
    return Plant(**base)


def _entries(count=48, **fields):
    start = NOW.replace(minute=0)
    return [
        {
            "datetime": (start + timedelta(hours=h)).isoformat(),
            "condition": "cloudy",
            "temperature": 8.0,
            "wind_speed": 10.0,
            "precipitation": 0.0,
            **fields,
        }
        for h in range(count)
    ]


def _latest(entries, weather_temperature=8.0, forecast_at=NOW):
    summary = summarize(entries, NOW)
    return latest_with_estimates(
        {
            "weather.forecast_maison": (
                NOW.isoformat(),
                "cloudy",
                {"temperature": weather_temperature, "humidity": 80},
            ),
            FORECAST_ENTITY: (forecast_at.isoformat(), "ok", summary),
        }
    )


def _inventory(*plants):
    return Inventory(list(plants))


# --- thresholds -------------------------------------------------------------------


def test_shipped_meteo_defaults_match_the_adr():
    meteo = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml").meteo
    assert (meteo.gel_horizon_h, meteo.pluie_horizon_h, meteo.vent_horizon_h) == (48, 24, 24)
    assert (meteo.vent_fort_kmh, meteo.pluie_mm) == (50.0, 1.0)


def test_an_outdoor_room_without_override_is_cold_below_gel_and_hot_above_canicule(tmp_path):
    thresholds = _load(tmp_path)
    jardin = thresholds.for_entity("jardin")
    assert (jardin.froid, jardin.chaud) == (0.0, 32.0)
    assert thresholds.for_entity("cuisine").froid == 15  # indoors keeps the defaults
    thresholds = _load(tmp_path, gel=-1, canicule=35)
    assert (thresholds.for_entity("jardin").froid, thresholds.for_entity("jardin").chaud) == (-1.0, 35.0)


def test_an_outdoor_room_override_wins(tmp_path):
    raw = _thresholds()
    raw["rooms"] = {"jardin": {"froid": -5, "chaud": 38}}
    path = tmp_path / "thresholds.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    jardin = load_thresholds(path).for_entity("jardin")
    assert (jardin.froid, jardin.chaud) == (-5.0, 38.0)


@pytest.mark.parametrize(
    ("meteo", "message"),
    [
        ({"gel_horizon_h": 0}, "gel_horizon_h"),
        ({"gel_horizon_h": 49}, "gel_horizon_h"),
        ({"pluie_horizon_h": 2.5}, "pluie_horizon_h"),
        ({"vent_horizon_h": True}, "vent_horizon_h"),
        ({"vent_fort_kmh": 0}, "vent_fort_kmh"),
        ({"vent_fort_kmh": "fort"}, "vent_fort_kmh"),
        ({"pluie_mm": -1}, "pluie_mm"),
        ({"neige": 3}, "unknown keys"),
    ],
)
def test_invalid_forecast_thresholds_stop_the_boot(tmp_path, meteo, message):
    with pytest.raises(SystemExit, match=message):
        _load(tmp_path, **meteo)


# --- horizons in the summary --------------------------------------------------------


def test_the_horizons_bound_what_the_summary_looks_at():
    entries = _entries()
    entries[30].update(temperature=-4.0, wind_speed=80.0, precipitation=5.0, condition="hail")
    wide = summarize(entries, NOW)
    assert wide["temperature_min"] == -4.0
    narrow = summarize(entries, NOW, gel_h=24, pluie_h=24, vent_h=24)
    assert narrow["temperature_min"] == 8.0
    assert narrow["vent_max_kmh_24h"] == 10.0 and narrow["orage_grele_24h"] is None
    long_wind = summarize(entries, NOW, vent_h=48, pluie_h=48)
    assert long_wind["vent_max_kmh_24h"] == 80.0 and long_wind["pluie_mm_24h"] == 5.0
    assert long_wind["orage_grele_24h"] == "hail"


# --- forecast States ----------------------------------------------------------------


def test_frost_is_forecast_against_the_species_threshold_and_the_zone_offset(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[20]["temperature"] = -3.0
    latest = _latest(entries)
    exposed = _plant(zone="massif")  # offset 0: -3 < -2
    sheltered = _plant(id="o2", nom="O2", zone="terrasse")  # offset +2: -1 > -2
    inventory = _inventory(exposed, sheltered)
    [etat] = forecast_states(exposed, inventory, latest, thresholds)
    assert (etat.state_id, etat.valeur, etat.seuil) == ("gel_prevu", -3.0, -2.0)
    assert etat.quand == entries[20]["datetime"]
    assert forecast_states(sheltered, inventory, latest, thresholds) == ()


def test_a_plant_without_species_threshold_uses_the_weather_gel(tmp_path):
    thresholds = _load(tmp_path)
    plant = _plant(exigences=PlantRequirements())
    inventory = _inventory(plant)
    entries = _entries()
    entries[3]["temperature"] = 0.5
    assert forecast_states(plant, inventory, _latest(entries), thresholds) == ()
    entries[3]["temperature"] = -0.5
    assert forecast_states(plant, inventory, _latest(entries), thresholds)[0].state_id == "gel_prevu"


def test_wind_and_storm_only_concern_fragile_plants(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[2].update(wind_speed=65.0)
    entries[5].update(condition="lightning-rainy")
    latest = _latest(entries)
    robust = _plant(fragile_vent=False)
    fragile = _plant(id="f", nom="F", fragile_vent=True)
    inventory = _inventory(robust, fragile)
    assert forecast_states(robust, inventory, latest, thresholds) == ()
    ids = [e.state_id for e in forecast_states(fragile, inventory, latest, thresholds)]
    assert ids == ["vent_fort", "orage_grele"]
    mild = _entries()
    mild[2].update(wind_speed=50.0)  # the threshold itself is not "above"
    assert forecast_states(fragile, inventory, _latest(mild), thresholds) == ()


def test_no_forecast_state_indoors_without_a_summary_or_with_a_stale_one(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries(temperature=-10.0)
    indoor = Plant(id="p", nom="P", espece="x", piece="cuisine", exigences=PlantRequirements())
    garden = _plant()
    inventory = _inventory(indoor, garden)
    latest = _latest(entries)
    assert forecast_states(indoor, inventory, latest, thresholds) == ()
    assert forecast_states(garden, inventory, latest, thresholds) != ()
    no_summary = {k: v for k, v in latest.items() if k != FORECAST_ENTITY}
    assert forecast_states(garden, inventory, no_summary, thresholds) == ()
    stale = _latest(entries, forecast_at=NOW - timedelta(hours=4))
    assert forecast_states(garden, inventory, stale, thresholds) == ()
    fresh_enough = _latest(entries, forecast_at=NOW - timedelta(hours=2))
    assert forecast_states(garden, inventory, fresh_enough, thresholds) != ()


# --- pushes ---------------------------------------------------------------------------


def test_frost_push_follows_the_winter_plan_of_the_plant(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries(temperature=-6.0)
    latest = _latest(entries)
    cases = {
        "rentrer": "à rentrer en Cuisine avant la nuit",
        "proteger": "voile d'hivernage",
    }
    for hivernage, expected in cases.items():
        plant = _plant(
            hivernage=hivernage, piece_hiver="cuisine" if hivernage == "rentrer" else None
        )
        [push] = prevision_sollicitations(_inventory(plant), thresholds, latest)
        assert push.type_ == "alerte_etat" and push.plante == "Olivier"
        assert push.cle == "alerte_etat:olivier:gel_prevu"
        assert "gel prévu" in push.texte and "-6 °C" in push.texte and expected in push.texte
    undecided_pot = _plant(hivernage=None, piece_hiver=None, mode="pot")
    [push] = prevision_sollicitations(_inventory(undecided_pot), thresholds, latest)
    assert "à rentrer ou à protéger" in push.texte
    ground = _plant(hivernage=None, piece_hiver=None, mode="pleine_terre")
    [push] = prevision_sollicitations(_inventory(ground), thresholds, latest)
    assert "paillage" in push.texte


def test_a_plant_left_outside_on_purpose_gets_no_frost_push(tmp_path):
    thresholds = _load(tmp_path)
    plant = _plant(hivernage="dehors", piece_hiver=None)
    latest = _latest(_entries(temperature=-6.0))
    assert forecast_states(plant, _inventory(plant), latest, thresholds)  # State stays
    assert prevision_sollicitations(_inventory(plant), thresholds, latest) == []


def test_wind_and_storm_pushes_name_the_figures_and_the_mode(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[2].update(wind_speed=72.0)
    entries[4].update(condition="hail")
    latest = _latest(entries)
    pot = _plant(fragile_vent=True, mode="pot")
    ground = _plant(id="g", nom="G", fragile_vent=True, mode="pleine_terre", hivernage=None, piece_hiver=None)
    pushes = {p.cle: p.texte for p in prevision_sollicitations(_inventory(pot, ground), thresholds, latest)}
    assert "72 km/h" in pushes["alerte_etat:olivier:vent_fort"]
    assert "couché au sol" in pushes["alerte_etat:olivier:vent_fort"]
    assert "tuteur" in pushes["alerte_etat:g:vent_fort"]
    assert "sous couvert" in pushes["alerte_etat:olivier:orage_grele"]
    assert "voile de protection" in pushes["alerte_etat:g:orage_grele"]


def _store(tmp_path, entries, weather_temperature=8.0):
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    store.save_cycle(
        NOW,
        [
            HaState(
                entity_id="weather.forecast_maison",
                state="cloudy",
                attributes={"temperature": weather_temperature, "humidity": 80},
            ),
            HaState(entity_id=FORECAST_ENTITY, state="ok", attributes=summarize(entries, NOW)),
        ],
    )
    return store


def test_pending_sollicitations_carry_the_forecast_pushes_and_skip_window_frost_for_the_garden(tmp_path):
    thresholds = _load(tmp_path)
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    store = _store(tmp_path, _entries(temperature=-6.0), weather_temperature=-6.0)
    inventory = _inventory(_plant())
    pending = pending_sollicitations(inventory, thresholds, calendar, store, NOW)
    keys = {p.cle for p in pending}
    assert "alerte_etat:olivier:gel_prevu" in keys
    gel = next(p for p in pending if p.cle == "consigne_meteo:gel")
    # The garden plant is not "sensible au froid du vitrage": no plant listed.
    assert "Olivier" not in gel.texte and "Plantes sensibles" not in gel.texte


def test_alerts_payload_lists_a_plant_with_only_a_forecast_state(tmp_path):
    thresholds = _load(tmp_path)
    store = _store(tmp_path, _entries(temperature=-6.0))
    body = alerts_payload(store, _inventory(_plant()), thresholds)
    [plant] = body["plantes"]
    assert plant["etats"]["ids"] == ["gel_prevu"]
    assert plant["etats"]["labels"] == ["gel prévu"]


def test_alerts_payload_is_empty_for_a_calm_forecast(tmp_path):
    thresholds = _load(tmp_path)
    store = _store(tmp_path, _entries())
    assert alerts_payload(store, _inventory(_plant()), thresholds)["plantes"] == []


# --- the LLM lines -----------------------------------------------------------------------


def test_the_llm_gets_the_declared_outdoor_facts_and_the_computed_forecast(tmp_path):
    thresholds = _load(tmp_path)
    plant = _plant(arrosage_exterieur="tolère la sécheresse", fragile_vent=True)
    inventory = _inventory(plant)
    entries = _entries()
    entries[2].update(wind_speed=65.0)
    lines = _outdoor_lines(plant, inventory, _latest(entries), thresholds)
    text = "\n".join(lines)
    assert "zone Massif nord" in text and "abri : decouvert" in text
    assert "mode : pot" in text and "hivernage : rentrer, pièce d'hiver Cuisine" in text
    assert "arrosage dehors : tolère la sécheresse" in text
    assert "prévision (calculée par l'agent) : vent fort prévu (65.0, seuil 50)" in text
    calm = "\n".join(_outdoor_lines(plant, inventory, _latest(_entries()), thresholds))
    assert "aucun risque météo détecté" in calm
    indoor = Plant(id="p", nom="P", espece="x", piece="cuisine", exigences=PlantRequirements())
    assert _outdoor_lines(indoor, _inventory(indoor), _latest(_entries()), thresholds) == []
