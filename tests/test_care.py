"""Care dues: pure retards and demande computation (verdicts #14/#25)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from agentjardinier.calendar import load_calendar
from agentjardinier.care import due_care
from agentjardinier.inventory import Plant, PlantRequirements

REPO_ROOT = Path(__file__).resolve().parents[1]
CALENDAR = load_calendar(REPO_ROOT / "config" / "calendar.yaml")

NOW = datetime(2026, 11, 19, 17, 0, tzinfo=UTC)  # November: repos, engrais closed


def _plant(groupe: str = "C") -> Plant:
    return Plant(
        id="kalanchoe",
        nom="Kalanchoé",
        espece="Kalanchoe blossfeldiana",
        piece="climate.salon",
        exigences=PlantRequirements(froid=10),
        lumiere="vif indirect",
        groupe=groupe,
        arrosage="sec complet",
        saisonnalite="hiver sec",
    )


def _iso(days_ago: int) -> str:
    return (NOW - timedelta(days=days_ago)).isoformat()


def test_arrosage_retard_beyond_the_saison_frequency():
    dues = due_care(_plant(), {"arrosage": (_iso(40), None)}, CALENDAR, NOW)
    assert len(dues.retards) == 1
    retard = dues.retards[0]
    assert retard.type_ == "arrosage"
    assert retard.jours == 40
    assert retard.frequence_jours == 30  # groupe C, repos (quasi-sec, NC)
    assert retard.saison == "repos"
    assert dues.demandes_arrosage == ()


def test_fresh_declaration_is_no_retard_and_no_demande():
    dues = due_care(_plant(), {"arrosage": (_iso(3), None)}, CALENDAR, NOW)
    assert dues.retards == ()
    assert dues.demandes_arrosage == ()


def test_boundary_frequency_exactly_met_is_no_retard():
    # 30 days = the frequency: not late (strict comparison, verdict #25).
    dues = due_care(_plant(), {"arrosage": (_iso(30), None)}, CALENDAR, NOW)
    assert dues.retards == ()


def test_no_arrosage_declaration_is_silence_plus_demande():
    dues = due_care(_plant(), {}, CALENDAR, NOW)
    assert dues.retards == ()  # never invent a date (repo law)
    assert dues.demandes_arrosage == ("Kalanchoé",)


def test_engrais_retard_only_inside_the_window():
    old = {"arrosage": (_iso(3), None), "engrais": (_iso(400), None)}
    # November: the window is closed, an old engrais never alerts.
    assert due_care(_plant(groupe="A"), old, CALENDAR, NOW).retards == ()
    # April: the window is open, past the group frequency => retard.
    april = datetime(2026, 4, 20, 17, 0, tzinfo=UTC)
    dues = due_care(_plant(groupe="A"), old, CALENDAR, april)
    engrais = [r for r in dues.retards if r.type_ == "engrais"]
    assert len(engrais) == 1
    assert engrais[0].frequence_jours == 30  # groupe A
    assert engrais[0].saison == "croissance"


def test_unparsable_date_neither_retards_nor_invents():
    dues = due_care(_plant(), {"arrosage": ("pas une date", None)}, CALENDAR, NOW)
    assert dues.retards == ()
    # The declaration exists, so no demande either.
    assert dues.demandes_arrosage == ()
