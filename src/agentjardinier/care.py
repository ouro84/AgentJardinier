"""Care dues: retards and missing declarations, pure functions (#14/#25).

Verdicts (grilling 2026-11-19, traced on issues #25 and #14):

- Retard types: arrosage (any saison) and engrais (only while the
  April-September window is open - the knowledge forbids fertilizer during
  the resting season, Clemson HGIC 1450). Rempotage/taille/bouturage never
  "run late": they speak through windows (guidance, #26).
- Comparison is direct, in days: (now - last declaration) > the group's
  saison frequency. Frequencies are fragile orders of magnitude (knowledge
  § 3.2.3): the message wording carries the sensorial-signal caveat
  (verdict #26, "le signal prime"), the computation stays unchanged.
- A plant with no declaration of the type never alerts, and no date is
  ever invented (repo law). The weekly recap asks for the missing arrosage
  declaration instead (verdict #25); alerts stay silent on it.

No I/O, no clock: (last declarations, calendar, now) -> dues. Changing a
verdict = changing tests (ADR 0002 discipline).

The week calendar (``care_schedule``, UI dashboard) projects the same dues
over a date range: the overdue entry on the first day IS ``due_care``
evaluated at that day (same arithmetic as ``/inventory`` retards), the
following échéances are projected from it. No declaration => no échéance.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from agentjardinier.calendar import Calendar
from agentjardinier.inventory import Plant

ARROSAGE = "arrosage"
ENGRAIS = "engrais"


@dataclass(frozen=True)
class Retard:
    """One overdue care: the plant, the type, the arithmetic behind it."""

    plant: Plant
    type_: str  # "arrosage" or "engrais"
    jours: int  # days since the last declaration of the type
    frequence_jours: int  # the group's saison frequency (fragile, § 3.2.3)
    saison: str


@dataclass(frozen=True)
class DueCare:
    """What is due for one plant: overdue cares + the missing arrosage ask."""

    retards: tuple[Retard, ...]
    # Canonical nom of plants with no arrosage declaration ever (verdict
    # #25: the recap asks for it, alerts stay silent).
    demandes_arrosage: tuple[str, ...]


def _days_since(value: str, now: datetime) -> int | None:
    """Whole days between the declared date and now; None if unparsable.

    An unparsable date computes nothing and invents nothing: no retard,
    and the declaration exists so no demande either.
    """
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return max((now - parsed).days, 0)


def due_care(
    plant: Plant,
    last_declarations: dict[str, tuple[str, str | None]],
    calendar: Calendar,
    now: datetime,
    pluie: bool = False,
) -> DueCare:
    """One plant's dues: retards (arrosage/engrais) + the missing-arrosage ask.

    ``pluie`` (ADR 0014): rain, observed or forecast, postpones the watering
    retard of an outdoor plant - the caller decides (``outdoor``), nothing is
    declared. Engrais is not affected.

    ``month`` is taken from ``now`` (the service clock, UTC): month-based
    windows are full months, the one-day drift around month edges is
    accepted (module docstring of ``calendar``).
    """
    month = now.month
    retards: list[Retard] = []
    saison = calendar.saison_for(month)
    demandes = (plant.nom,) if ARROSAGE not in last_declarations else ()
    if plant.groupe is None:
        # An Ébauche (ADR 0008): no fiche, no watering group - no rhythm is
        # ever invented for it.
        return DueCare(retards=(), demandes_arrosage=demandes)

    arrosage_record = last_declarations.get(ARROSAGE)
    if arrosage_record is not None:
        jours = _days_since(arrosage_record[0], now)
        frequence = calendar.arrosage_jours(plant.groupe, month)
        if jours is not None and jours > frequence and not pluie:
            retards.append(
                Retard(plant, ARROSAGE, jours, frequence, saison)
            )

    if calendar.engrais_ouvert(month, plant):
        engrais_record = last_declarations.get(ENGRAIS)
        if engrais_record is not None:
            jours = _days_since(engrais_record[0], now)
            frequence = calendar.engrais_jours(plant.groupe)
            if jours is not None and jours > frequence:
                retards.append(
                    Retard(plant, ENGRAIS, jours, frequence, saison)
                )

    return DueCare(retards=tuple(retards), demandes_arrosage=demandes)


@dataclass(frozen=True)
class Echeance:
    """One projected care due on a calendar day (week calendar, UI)."""

    plant: Plant
    type_: str  # "arrosage" or "engrais"
    date: date
    en_retard: bool
    jours_retard: int  # days past the due date, 0 when not late


def _frequence(plant: Plant, type_: str, calendar: Calendar, day: date) -> int:
    if type_ == ARROSAGE:
        return calendar.arrosage_jours(plant.groupe, day.month)
    return calendar.engrais_jours(plant.groupe)


def _allowed(type_: str, calendar: Calendar, day: date, plant: Plant) -> bool:
    # Engrais only falls on days of the open window (Clemson HGIC 1450),
    # the plant's fiche window first (ADR 0009).
    return type_ != ENGRAIS or calendar.engrais_ouvert(day.month, plant)


def _next_due(
    plant: Plant, type_: str, calendar: Calendar, anchor: date, fin: date
) -> date | None:
    """First allowed day at least one frequency after ``anchor``, <= fin.

    The frequency is the one of the candidate day's month ("mois de
    l'échéance"), so a projection crossing a saison edge picks up the new
    rhythm.
    """
    day = anchor + timedelta(days=1)
    while day <= fin:
        if (day - anchor).days >= _frequence(
            plant, type_, calendar, day
        ) and _allowed(type_, calendar, day, plant):
            return day
        day += timedelta(days=1)
    return None


def care_schedule(
    plant: Plant,
    last_declarations: dict[str, tuple[str, str | None]],
    calendar: Calendar,
    now: datetime,
    debut: date,
    jours: int,
) -> tuple[Echeance, ...]:
    """Arrosage/engrais échéances of one plant from ``debut`` over ``jours`` days.

    - Overdue: ``due_care`` evaluated on ``debut`` at the service clock's
      time of day (so ``debut`` = today gives exactly the ``/inventory``
      retards). An overdue care lands on ``debut`` with ``en_retard`` and
      the days past its due date (``jours - frequence_jours``).
    - Otherwise the first échéance is the first day of the range where the
      days since the declaration reach the frequency (the day before
      ``due_care`` would flag it).
    - Next échéances are projected from the previous due date (due date +
      N, + 2N...), never doubling the overdue entry on ``debut``.
    - No declaration of the type, or an unparsable date: no échéance, no
      date is ever invented (repo law, Mode dégradé).
    """
    if plant.groupe is None:
        return ()  # an Ébauche has no rhythm to project (ADR 0008)
    fin = debut + timedelta(days=jours - 1)
    clock = now.timetz()
    retards = {
        retard.type_: retard
        for retard in due_care(
            plant, last_declarations, calendar, datetime.combine(debut, clock)
        ).retards
    }
    out: list[Echeance] = []
    for type_ in (ARROSAGE, ENGRAIS):
        record = last_declarations.get(type_)
        if record is None:
            continue
        retard = retards.get(type_)
        anchor: date | None
        if retard is not None:
            jours_retard = retard.jours - retard.frequence_jours
            out.append(Echeance(plant, type_, debut, True, jours_retard))
            anchor = debut - timedelta(days=jours_retard)
        else:
            anchor = None
            day = debut
            while day <= fin:
                elapsed = _days_since(record[0], datetime.combine(day, clock))
                if elapsed is None:
                    break
                if elapsed >= _frequence(plant, type_, calendar, day) and _allowed(
                    type_, calendar, day, plant
                ):
                    anchor = day
                    out.append(Echeance(plant, type_, day, False, 0))
                    break
                day += timedelta(days=1)
        while anchor is not None:
            anchor = _next_due(plant, type_, calendar, anchor, fin)
            if anchor is not None and anchor > debut:
                out.append(Echeance(plant, type_, anchor, False, 0))
            # anchor <= debut: a past due already folded into the overdue entry.
    return tuple(out)
