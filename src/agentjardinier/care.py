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
"""

from dataclasses import dataclass
from datetime import UTC, datetime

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
) -> DueCare:
    """One plant's dues: retards (arrosage/engrais) + the missing-arrosage ask.

    ``month`` is taken from ``now`` (the service clock, UTC): month-based
    windows are full months, the one-day drift around month edges is
    accepted (module docstring of ``calendar``).
    """
    month = now.month
    retards: list[Retard] = []
    saison = calendar.saison_for(month)

    arrosage_record = last_declarations.get(ARROSAGE)
    if arrosage_record is not None:
        jours = _days_since(arrosage_record[0], now)
        frequence = calendar.arrosage_jours(plant.groupe, month)
        if jours is not None and jours > frequence:
            retards.append(
                Retard(plant, ARROSAGE, jours, frequence, saison)
            )

    if calendar.engrais_ouvert(month):
        engrais_record = last_declarations.get(ENGRAIS)
        if engrais_record is not None:
            jours = _days_since(engrais_record[0], now)
            frequence = calendar.engrais_jours(plant.groupe)
            if jours is not None and jours > frequence:
                retards.append(
                    Retard(plant, ENGRAIS, jours, frequence, saison)
                )

    demandes = (plant.nom,) if ARROSAGE not in last_declarations else ()
    return DueCare(retards=tuple(retards), demandes_arrosage=demandes)
