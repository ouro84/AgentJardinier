"""Advice factor families: the S4 trace of every Conseil (ADR 0010 as amended).

Pure: no HTTP, no clock, no store. ``advice`` computes these factors, writes
them into the prompt (a family only counts when the LLM received it) and
stores them with the Conseil.

Five families, in this locked order:

- ``climat``: an out-of-zone room State;
- ``entretien``: an overdue care computed by the app (``care.due_care``);
- ``lumiere``: for the plants of the camera room, the share of naturally lit
  readings among the sun-up readings over 7 days falls under a data
  threshold; under ``RELEVES_JOUR_MIN`` sun-up readings there is no data and
  no factor. A rolling window, not the last reading: the Sunday 19h recap
  falls after sunset most of the year;
- ``saison``: a calendar window open this month for the plant (rempotage,
  taille, bouturage, engrais, species guidance note); an all-year window
  says nothing about the season and never counts;
- ``meteo``: the outdoor temperature is under ``gel`` or over ``canicule``
  (the weather consigne thresholds, data).

A Conseil is a multi-factor **candidate** when one of its plants cumulates at
least two active families.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agentjardinier.calendar import Calendar
from agentjardinier.inventory import Plant
from agentjardinier.thresholds import MeteoThresholds

FAMILLES = ("climat", "entretien", "lumiere", "saison", "meteo")
RELEVES_JOUR_MIN = 12
_SOLEIL_LEVE = "above_horizon"
_NATURELLE = "naturelle"
_WEATHER_ENTITY_ID = "weather.forecast_maison"
_SEASON_ACTIONS = ("rempotage", "taille", "bouturage")
_ALL_YEAR = frozenset(range(1, 13))


@dataclass(frozen=True)
class LumiereResume:
    """Sun-up readings of the camera room over the window."""

    releves_jour: int
    naturelle: int
    seuil: float

    @property
    def part(self) -> float | None:
        return self.naturelle / self.releves_jour if self.releves_jour else None

    @property
    def active(self) -> bool:
        part = self.part
        return (
            self.releves_jour >= RELEVES_JOUR_MIN and part is not None and part < self.seuil
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "releves_jour": self.releves_jour,
            "naturelle": self.naturelle,
            "part": self.part,
            "active": self.active,
        }


def lumiere_resume(rows: Sequence[Mapping[str, Any]], seuil: float) -> LumiereResume:
    """Summarise readings (already limited to the window) for the light factor."""
    jour = [row for row in rows if row.get("soleil") == _SOLEIL_LEVE]
    naturelle = sum(1 for row in jour if row.get("lumiere") == _NATURELLE)
    return LumiereResume(releves_jour=len(jour), naturelle=naturelle, seuil=seuil)


def meteo_marqueur(
    latest: Mapping[str, tuple[str, str, dict[str, Any]]], meteo: MeteoThresholds
) -> str | None:
    """``gel``/``canicule`` from the latest weather snapshot; None otherwise."""
    row = latest.get(_WEATHER_ENTITY_ID)
    if row is None:
        return None
    temperature = row[2].get("temperature")
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
        return None  # no measure, nothing invented (SPEC fait loi)
    if temperature < meteo.gel:
        return "gel"
    if temperature > meteo.canicule:
        return "canicule"
    return None


def _seasonal(months: Sequence[int], month: int) -> bool:
    return month in months and set(months) != _ALL_YEAR


def fenetres_ouvertes(plant: Plant, calendar: Calendar, month: int) -> tuple[str, ...]:
    """Calendar windows open this month for the plant, all-year ones excluded.

    An Ébauche (no group, ADR 0008) gets no species advice: no season factor.
    """
    if plant.groupe is None or plant.a_documenter:
        return ()
    ouvertes = [
        action
        for action in _SEASON_ACTIONS
        if _seasonal(calendar.window_for(action, plant).months_for(plant.espece), month)
    ]
    engrais = plant.fenetres.get("engrais") or calendar.engrais_fenetre
    if _seasonal(tuple(engrais), month):
        ouvertes.append("engrais")
    note = calendar.note_for(plant)
    if note is not None and _seasonal(note.fenetre, month):
        ouvertes.append("note")
    return tuple(ouvertes)


@dataclass(frozen=True)
class FacteursPlante:
    """One plant's factors at Conseil time."""

    climat: tuple[str, ...]
    entretien: tuple[str, ...]
    lumiere: LumiereResume | None  # None outside the camera room
    saison: tuple[str, ...]
    meteo: str | None

    def familles(self) -> tuple[str, ...]:
        actives = {
            "climat": bool(self.climat),
            "entretien": bool(self.entretien),
            "lumiere": self.lumiere is not None and self.lumiere.active,
            "saison": bool(self.saison),
            "meteo": self.meteo is not None,
        }
        return tuple(famille for famille in FAMILLES if actives[famille])

    def as_dict(self) -> dict[str, Any]:
        return {
            "climat": list(self.climat),
            "entretien": list(self.entretien),
            "lumiere": self.lumiere.as_dict() if self.lumiere is not None else None,
            "saison": list(self.saison),
            "meteo": self.meteo,
            "familles": list(self.familles()),
        }


def is_candidate(facteurs: Mapping[str, Mapping[str, Any]]) -> bool:
    """A multi-factor candidate: one plant with at least two active families."""
    return any(len(f.get("familles", ())) >= 2 for f in facteurs.values())
