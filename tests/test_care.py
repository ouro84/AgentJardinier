"""Care dues: pure retards and demande computation (verdicts #14/#25)."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from agentjardinier.calendar import load_calendar
from agentjardinier.care import care_schedule, due_care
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


# --- care_schedule: the week calendar projection (UI dashboard) ---------


def _midnight(day: date) -> str:
    return datetime(day.year, day.month, day.day, tzinfo=UTC).isoformat()


def _dates(echeances, type_: str) -> list[tuple[date, bool, int]]:
    return [
        (e.date, e.en_retard, e.jours_retard) for e in echeances if e.type_ == type_
    ]


def test_schedule_overdue_lands_on_debut_and_matches_due_care():
    debut = date(2026, 11, 28)
    now = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)
    decls = {"arrosage": (_midnight(date(2026, 11, 11)), None)}
    plant = _plant(groupe="A")  # repos: 14 days
    schedule = care_schedule(plant, decls, CALENDAR, now, debut, 14)
    retard = due_care(plant, decls, CALENDAR, now).retards[0]
    # Due 11-25 (11-11 + 14): 3 days late on debut, next due 12-09.
    assert _dates(schedule, "arrosage") == [
        (debut, True, retard.jours - retard.frequence_jours),
        (date(2026, 12, 9), False, 0),
    ]
    assert retard.jours - retard.frequence_jours == 3


def test_schedule_long_overdue_skips_missed_dues_before_debut():
    debut = date(2026, 11, 28)
    now = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)
    # 20 days late (due 11-08): 11-22 is a past due folded into the
    # overdue entry, the next projection is 12-06.
    decls = {"arrosage": (_midnight(date(2026, 10, 25)), None)}
    schedule = care_schedule(_plant(groupe="A"), decls, CALENDAR, now, debut, 10)
    assert _dates(schedule, "arrosage") == [
        (debut, True, 20),
        (date(2026, 12, 6), False, 0),
    ]


def test_schedule_due_exactly_on_debut_is_not_late():
    debut = date(2026, 11, 28)
    now = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)
    decls = {"arrosage": (_midnight(date(2026, 10, 29)), None)}  # 30 days, C
    schedule = care_schedule(_plant(groupe="C"), decls, CALENDAR, now, debut, 7)
    assert _dates(schedule, "arrosage") == [(debut, False, 0)]


def test_schedule_projects_recurring_dues_with_the_echeance_month_rhythm():
    # Late March (repos, A = 14 days) into April (croissance, A = 7 days):
    # each échéance takes the frequency of its own month.
    debut = date(2027, 3, 25)
    now = datetime(2027, 3, 25, 8, 0, tzinfo=UTC)
    decls = {"arrosage": (_midnight(date(2027, 3, 20)), None)}
    schedule = care_schedule(_plant(groupe="A"), decls, CALENDAR, now, debut, 31)
    assert _dates(schedule, "arrosage") == [
        (date(2027, 4, 1), False, 0),
        (date(2027, 4, 8), False, 0),
        (date(2027, 4, 15), False, 0),
        (date(2027, 4, 22), False, 0),
    ]


def test_schedule_without_declaration_or_with_bad_date_is_empty():
    debut = date(2026, 11, 28)
    now = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)
    assert care_schedule(_plant(), {}, CALENDAR, now, debut, 31) == ()
    bad = {"arrosage": ("pas une date", None), "engrais": ("nope", None)}
    assert care_schedule(_plant(), bad, CALENDAR, now, debut, 31) == ()


def test_schedule_engrais_only_on_open_window_days():
    now = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)
    decls = {"engrais": (_midnight(date(2026, 9, 1)), None)}
    plant = _plant(groupe="A")  # engrais every 30 days
    # November: window closed, nothing at all (not even overdue).
    assert care_schedule(plant, decls, CALENDAR, now, date(2026, 11, 28), 31) == ()
    # Late March: closed on debut, the first échéance waits for 1 April.
    schedule = care_schedule(plant, decls, CALENDAR, now, date(2027, 3, 28), 7)
    assert _dates(schedule, "engrais") == [(date(2027, 4, 1), False, 0)]


def test_schedule_engrais_overdue_inside_the_window():
    now = datetime(2026, 6, 10, 9, 0, tzinfo=UTC)
    decls = {"engrais": (_midnight(date(2026, 5, 1)), None)}  # 40 days, A = 30
    schedule = care_schedule(
        _plant(groupe="A"), decls, CALENDAR, now, date(2026, 6, 10), 31
    )
    # Due 05-31, 10 days late; next projection 06-30.
    assert _dates(schedule, "engrais") == [
        (date(2026, 6, 10), True, 10),
        (date(2026, 6, 30), False, 0),
    ]
