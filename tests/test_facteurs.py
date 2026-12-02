"""Advice factor families for S4 (ADR 0010 as amended): pure, zero network."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from agentjardinier.calendar import load_calendar
from agentjardinier.facteurs import (
    FacteursPlante,
    fenetres_ouvertes,
    is_candidate,
    lumiere_resume,
    meteo_marqueur,
)
from agentjardinier.inventory import Plant, PlantRequirements
from agentjardinier.thresholds import MeteoThresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
CALENDAR = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def _plant(espece: str, groupe: str | None = "A") -> Plant:
    return Plant(
        id="p",
        nom="Plante",
        espece=espece,
        piece="climate.salon",
        exigences=PlantRequirements(),
        groupe=groupe,
    )


def _reading(hours_ago: int, lumiere: str, soleil: str) -> dict:
    return {
        "horodatage": (NOW - timedelta(hours=hours_ago)).isoformat(),
        "lumiere": lumiere,
        "soleil": soleil,
        "luminance": 50.0,
        "saturation": 30.0,
    }


# --- lumière: share of naturally lit readings among sun-up readings, 7 days ---


def test_dark_daytime_room_activates_the_light_family():
    rows = [_reading(h, "sombre", "above_horizon") for h in range(10)]
    rows += [_reading(h, "naturelle", "above_horizon") for h in range(10, 14)]
    # Night readings never count, whatever their category.
    rows += [_reading(h, "artificielle", "below_horizon") for h in range(14, 60)]
    resume = lumiere_resume(rows, seuil=0.5)
    assert (resume.releves_jour, resume.naturelle) == (14, 4)
    assert resume.part == 4 / 14
    assert resume.active is True


def test_well_lit_daytime_room_keeps_the_light_family_off():
    rows = [_reading(h, "naturelle", "above_horizon") for h in range(20)]
    rows += [_reading(h, "artificielle", "below_horizon") for h in range(20, 80)]
    assert lumiere_resume(rows, seuil=0.5).active is False


def test_too_few_daytime_readings_keep_the_light_family_off():
    rows = [_reading(h, "sombre", "above_horizon") for h in range(11)]
    resume = lumiere_resume(rows, seuil=0.5)
    assert resume.part == 0.0
    assert resume.active is False  # under 12 sun-up readings: no data, no factor


def test_no_reading_at_all():
    resume = lumiere_resume([], seuil=0.5)
    assert resume.part is None and resume.active is False


# --- météo: the consigne thresholds, from data ---


def _weather(temperature):
    return {"weather.forecast_maison": ("2026-12-10T12:00:00+00:00", "cloudy", {"temperature": temperature})}


def test_weather_marker_uses_the_data_thresholds():
    meteo = MeteoThresholds(gel=0.0, canicule=32.0)
    assert meteo_marqueur(_weather(-2.0), meteo) == "gel"
    assert meteo_marqueur(_weather(33.5), meteo) == "canicule"
    assert meteo_marqueur(_weather(12.0), meteo) is None
    assert meteo_marqueur(_weather(3.0), MeteoThresholds(gel=5.0, canicule=32.0)) == "gel"


def test_weather_marker_invents_nothing_without_a_measure():
    meteo = MeteoThresholds(gel=0.0, canicule=32.0)
    assert meteo_marqueur({}, meteo) is None
    assert meteo_marqueur(_weather(None), meteo) is None


# --- saison: windows open this month, all-year windows excluded ---


def test_open_season_windows_for_the_month():
    ficus = _plant("Ficus benjamina")
    assert fenetres_ouvertes(ficus, CALENDAR, 4) == ("rempotage", "taille", "bouturage", "engrais")
    assert fenetres_ouvertes(ficus, CALENDAR, 12) == ()


def test_all_year_windows_do_not_count():
    pothos = _plant("Epipremnum aureum")  # bouturage open 12 months
    assert fenetres_ouvertes(pothos, CALENDAR, 12) == ()
    assert "bouturage" not in fenetres_ouvertes(pothos, CALENDAR, 5)


def test_species_guidance_note_counts_in_its_window():
    kalanchoe = _plant("Kalanchoe blossfeldiana", groupe="C")
    assert fenetres_ouvertes(kalanchoe, CALENDAR, 12) == ("note",)


def test_an_ebauche_has_no_season_factor():
    assert fenetres_ouvertes(_plant("Ficus benjamina", groupe=None), CALENDAR, 4) == ()


# --- families and candidates ---


def test_active_families_in_the_locked_order():
    facteurs = FacteursPlante(
        climat=("air_sec",),
        entretien=("arrosage",),
        lumiere=lumiere_resume([], seuil=0.5),
        saison=(),
        meteo="gel",
    )
    assert facteurs.familles() == ("climat", "entretien", "meteo")
    dumped = facteurs.as_dict()
    assert dumped["familles"] == ["climat", "entretien", "meteo"]
    assert dumped["lumiere"] == {"releves_jour": 0, "naturelle": 0, "part": None, "active": False}


def test_candidate_needs_two_families_on_one_plant():
    one = {"familles": ["climat"]}
    two = {"familles": ["climat", "entretien"]}
    assert is_candidate({"A": one, "B": one}) is False
    assert is_candidate({"A": one, "B": two}) is True
    assert is_candidate({}) is False
