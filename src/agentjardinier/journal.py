"""Relevance journal rules (ADR 0010, issue #22): what a Notation is.

Locked verdict (grilling 2026-11-30, ADR 0010):

- Two families of rated items: pushed Sollicitations (``sollicitations_log``)
  and Conseils asked by Arnaud (``advice_log``). One Notation per item,
  append-only, the latest wins.
- Three levels: pertinent, non pertinent, dangereux. Dangereux needs a
  motif and counts as non pertinent for S1; it blocks nothing live.
- Two channels: the UI (E7) and Hermes (tool ``rate``), recorded with the
  Notation.
- "Actionnable" (S3) is deduced at push time, per type: every family
  carrying an action is; the weekly recap only when it carries its Conseil.
"""

CIBLES = ("sollicitation", "conseil")
NOTES = ("pertinent", "non_pertinent", "dangereux")
CANAUX = ("ui", "hermes")

# Pushed families that always carry an action (ADR 0010, S3).
_ACTIONABLE_TYPES = frozenset({"alerte_etat", "retard", "consigne_meteo", "guidance"})


class JournalError(ValueError):
    """A Notation that breaks the ADR 0010 rules."""


def is_actionable(type_: str, *, conseil_inclus: bool = False) -> bool:
    """S3 flag of a pushed Sollicitation, deduced at push time."""
    if type_ == "recap":
        return conseil_inclus
    return type_ in _ACTIONABLE_TYPES


def validate_notation(cible: str, note: str, motif: str | None, canal: str) -> None:
    """Raise JournalError unless the Notation follows ADR 0010."""
    if cible not in CIBLES:
        raise JournalError(f"unknown target '{cible}' (expected one of {CIBLES})")
    if note not in NOTES:
        raise JournalError(f"unknown note '{note}' (expected one of {NOTES})")
    if canal not in CANAUX:
        raise JournalError(f"unknown channel '{canal}' (expected one of {CANAUX})")
    if note == "dangereux" and not (motif or "").strip():
        raise JournalError("a 'dangereux' Notation needs a motif")
