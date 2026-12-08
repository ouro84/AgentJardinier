"""Rain postpones an outdoor plant's watering advice (ADR 0014): the rule, the
observed-rain store queries, the polling summary and the surfaces. Rain never
creates a Declaration."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import respx
import yaml
from pydantic import SecretStr

from agentjardinier import rooms
from agentjardinier.advice import plant_factors
from agentjardinier.alerts import pending_sollicitations
from agentjardinier.calendar import load_calendar
from agentjardinier.care import ARROSAGE, ENGRAIS, due_care
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.forecast import summarize
from agentjardinier.facteurs import LumiereResume
from agentjardinier.ha_client import HaClient, HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.outdoor import pluie_repousse_arrosage
from agentjardinier.polling import PollingLoop
from agentjardinier.rooms import Room, RoomRegistry, Zone, latest_with_estimates
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.sources import FORECAST_ENTITY
from agentjardinier.stores import InMemorySnapshotStore
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 8, 14, 20, tzinfo=UTC)
BASE_URL = "http://192.0.2.10:8123"


@pytest.fixture(autouse=True)
def _garden():
    rooms.configure(
        RoomRegistry(
            rooms=(
                Room("climate.salon", "Salon", 0.0, 0.0),
                Room(
                    "jardin",
                    "Jardin",
                    exterieur=True,
                    zones=(
                        Zone("massif", "Massif nord"),
                        Zone("auvent", "Auvent", None, "sous_abri"),
                    ),
                ),
            )
        )
    )
    yield
    rooms.configure(rooms.EMPTY)


def _thresholds(**meteo):
    raw = yaml.safe_load((REPO_ROOT / "config" / "thresholds.yaml").read_text(encoding="utf-8"))
    raw["meteo"] = {**raw["meteo"], **meteo}
    return raw


def _load(tmp_path, **meteo):
    path = tmp_path / "thresholds.yaml"
    path.write_text(yaml.safe_dump(_thresholds(**meteo)), encoding="utf-8")
    return load_thresholds(path)


def _plant(**overrides) -> Plant:
    base = dict(
        id="olivier", nom="Olivier", espece="Olea europaea", piece="jardin",
        zone="massif", mode="pot", exigences=PlantRequirements(froid=-8.0),
        groupe="B", arrosage="tous les 7 jours", saisonnalite="x", lumiere="plein soleil",
    )
    base.update(overrides)
    return Plant(**base)


def _entries(**fields):
    start = NOW.replace(minute=0)
    return [
        {
            "datetime": (start + timedelta(hours=h)).isoformat(),
            "condition": "cloudy", "temperature": 8.0, "wind_speed": 10.0,
            "precipitation": 0.0, **fields,
        }
        for h in range(48)
    ]


def _latest(entries, last_rain=None, forecast_at=NOW):
    summary = summarize(entries, NOW)
    summary["pluie_observee_le"] = last_rain
    return latest_with_estimates(
        {
            "weather.forecast_maison": (NOW.isoformat(), "cloudy", {"temperature": 8.0}),
            FORECAST_ENTITY: (forecast_at.isoformat(), "ok", summary),
        }
    )


# --- the rule ---------------------------------------------------------------------


def test_forecast_rain_postpones_watering(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[3]["precipitation"] = 1.5
    info = pluie_repousse_arrosage(_plant(), _latest(entries), thresholds, NOW)
    assert (info.raison, info.mm, info.quand) == ("prevue", 1.5, None)


def test_a_drizzle_under_the_threshold_does_not(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[3]["precipitation"] = 0.4
    assert pluie_repousse_arrosage(_plant(), _latest(entries), thresholds, NOW) is None
    thresholds = _load(tmp_path, pluie_mm=0.3)
    assert pluie_repousse_arrosage(_plant(), _latest(entries), thresholds, NOW).raison == "prevue"


def test_observed_rain_counts_within_its_window_only(tmp_path):
    thresholds = _load(tmp_path)  # 48 h
    recent = (NOW - timedelta(hours=40)).isoformat()
    old = (NOW - timedelta(hours=60)).isoformat()
    info = pluie_repousse_arrosage(_plant(), _latest(_entries(), recent), thresholds, NOW)
    assert (info.raison, info.mm, info.quand) == ("observee", None, recent)
    assert pluie_repousse_arrosage(_plant(), _latest(_entries(), old), thresholds, NOW) is None
    wider = _load(tmp_path, pluie_observee_h=72)
    assert pluie_repousse_arrosage(_plant(), _latest(_entries(), old), wider, NOW) is not None
    future = (NOW + timedelta(hours=1)).isoformat()  # clock skew: never trusted
    assert pluie_repousse_arrosage(_plant(), _latest(_entries(), future), thresholds, NOW) is None


def test_forecast_wins_over_observed_rain(tmp_path):
    thresholds = _load(tmp_path)
    entries = _entries()
    entries[1]["precipitation"] = 2.0
    info = pluie_repousse_arrosage(
        _plant(), _latest(entries, (NOW - timedelta(hours=1)).isoformat()), thresholds, NOW
    )
    assert info.raison == "prevue"


def test_a_sheltered_plant_indoors_or_without_a_forecast_is_never_postponed(tmp_path):
    thresholds = _load(tmp_path)
    rainy = _entries(precipitation=5.0)
    latest = _latest(rainy, NOW.isoformat())
    assert pluie_repousse_arrosage(_plant(zone="auvent"), latest, thresholds, NOW) is None
    indoor = Plant(id="p", nom="P", espece="x", piece="climate.salon", exigences=PlantRequirements())
    assert pluie_repousse_arrosage(indoor, latest, thresholds, NOW) is None
    no_summary = {k: v for k, v in latest.items() if k != FORECAST_ENTITY}
    assert pluie_repousse_arrosage(_plant(), no_summary, thresholds, NOW) is None
    stale = _latest(rainy, NOW.isoformat(), forecast_at=NOW - timedelta(hours=4))
    assert pluie_repousse_arrosage(_plant(), stale, thresholds, NOW) is None


# --- due_care ---------------------------------------------------------------------------


def test_due_care_drops_only_the_watering_retard_when_it_rains():
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    plant = _plant()
    long_ago = (NOW - timedelta(days=90)).isoformat()
    declarations = {ARROSAGE: (long_ago, None), ENGRAIS: (long_ago, None)}
    dry = due_care(plant, declarations, calendar, NOW)
    assert ARROSAGE in {r.type_ for r in dry.retards}
    wet = due_care(plant, declarations, calendar, NOW, pluie=True)
    assert ARROSAGE not in {r.type_ for r in wet.retards}
    assert {r.type_ for r in wet.retards} == {r.type_ for r in dry.retards} - {ARROSAGE}
    assert wet.demandes_arrosage == dry.demandes_arrosage == ()


# --- store: last observed rain ------------------------------------------------------------


def _weather(state):
    return HaState(entity_id="weather.forecast_maison", state=state, attributes={"temperature": 5.0})


@pytest.fixture(params=["memory", "sqlite"])
def store(request, tmp_path):
    if request.param == "memory":
        return InMemorySnapshotStore()
    sqlite = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    sqlite.migrate()
    return sqlite


def test_last_rain_since_returns_the_latest_rainy_snapshot(store):
    store.save_cycle(NOW - timedelta(days=3), [_weather("rainy")])
    store.save_cycle(NOW - timedelta(days=2), [_weather("pouring")])
    store.save_cycle(NOW - timedelta(days=1), [_weather("cloudy")])
    found = store.last_rain_since(NOW - timedelta(days=7))
    assert datetime.fromisoformat(found.replace("Z", "+00:00")) == NOW - timedelta(days=2)
    assert store.last_rain_since(NOW - timedelta(hours=30)) is None  # only a dry one after


def test_last_rain_since_ignores_other_entities_and_dry_states(store):
    store.save_cycle(
        NOW,
        [
            HaState(entity_id="climate.salon", state="rainy", attributes={}),
            _weather("sunny"),
        ],
    )
    assert store.last_rain_since(NOW - timedelta(days=7)) is None


# --- polling summary ----------------------------------------------------------------------


def _listing(weather_state):
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads((FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8"))
    weather["state"] = weather_state
    return [*airzone, weather]


def _forecast_body():
    return json.loads((FIXTURES / "weather_get_forecasts_hourly.json").read_text(encoding="utf-8"))


async def _cycle(store, weather_state, at):
    async def no_sleep(_s):
        return None

    loop = PollingLoop(
        client=HaClient(BASE_URL, SecretStr("ha-token-value")),
        store=store, runtime=RuntimeStatus(), retention_days=365,
        clock=lambda: at, sleep=no_sleep, backoff_seconds=(0.0,),
    )
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{BASE_URL}/api/states").respond(200, json=_listing(weather_state))
        mock.post(f"{BASE_URL}/api/services/weather/get_forecasts").respond(200, json=_forecast_body())
        await loop.run_cycle()
    states = {s.entity_id: s for s in store.cycles[-1][1]}
    return states[FORECAST_ENTITY].attributes["pluie_observee_le"]


async def test_the_summary_carries_the_rain_of_this_very_cycle():
    store = InMemorySnapshotStore()
    assert await _cycle(store, "rainy", NOW) == NOW.isoformat()


async def test_the_summary_carries_the_last_rain_from_the_history():
    store = InMemorySnapshotStore()
    earlier = NOW - timedelta(hours=20)
    await _cycle(store, "rainy", earlier)
    assert await _cycle(store, "cloudy", NOW) == earlier.isoformat()


async def test_no_recent_rain_means_none():
    store = InMemorySnapshotStore()
    store.save_cycle(NOW - timedelta(days=9), [_weather("rainy")])  # beyond the lookback
    assert await _cycle(store, "cloudy", NOW) is None


# --- surfaces -------------------------------------------------------------------------------


def _sqlite_with(tmp_path, entries, last_rain=None):
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    summary = summarize(entries, NOW)
    summary["pluie_observee_le"] = last_rain
    store.save_cycle(
        NOW,
        [
            HaState(entity_id="weather.forecast_maison", state="cloudy", attributes={"temperature": 8.0}),
            HaState(entity_id=FORECAST_ENTITY, state="ok", attributes=summary),
        ],
    )
    return store


def test_pushes_drop_the_watering_retard_when_it_rains_and_keep_it_otherwise(tmp_path):
    thresholds = _load(tmp_path)
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    plant = _plant()
    long_ago = NOW - timedelta(days=90)

    def retards(name, entries, last_rain=None):
        folder = tmp_path / name
        folder.mkdir()
        store = _sqlite_with(folder, entries, last_rain)
        store.create_declaration(plant.nom, "arrosage", long_ago.date().isoformat())
        out = pending_sollicitations(Inventory([plant]), thresholds, calendar, store, NOW)
        declared = store.last_declaration_per_type(plant.nom)
        return {p.cle for p in out if p.type_ == "retard"}, declared

    dry, _ = retards("dry", _entries())
    assert "retard:olivier:arrosage" in dry
    forecast = _entries()
    forecast[4]["precipitation"] = 2.0
    wet, declared = retards("wet", forecast)
    assert "retard:olivier:arrosage" not in wet
    observed, _ = retards("seen", _entries(), (NOW - timedelta(hours=10)).isoformat())
    assert "retard:olivier:arrosage" not in observed
    # Rain never writes a Declaration: only the one Arnaud made exists.
    assert declared["arrosage"][0] == long_ago.date().isoformat()
    assert set(declared) == {"arrosage"}


def test_the_conseil_prompt_says_why_no_watering_is_advised(tmp_path):
    thresholds = _load(tmp_path)
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    plant = _plant()
    inventory = Inventory([plant])
    entries = _entries()
    entries[2]["precipitation"] = 3.0
    lumiere = LumiereResume(releves_jour=0, naturelle=0, seuil=0.5)
    _facteurs, lines = plant_factors(
        plant, inventory, _latest(entries), thresholds, calendar, {}, lumiere, None, NOW
    )
    text = "\n".join(lines)
    assert "3 mm prévus" in text and "retard d'arrosage est repoussé" in text
    _f, dry_lines = plant_factors(
        plant, inventory, _latest(_entries()), thresholds, calendar, {}, lumiere, None, NOW
    )
    assert "Pluie (calculée par l'agent)" not in "\n".join(dry_lines)
