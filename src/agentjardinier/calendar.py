"""Seasonal calendar: YAML data, never code (issue #26, verdict 2026-11-19).

- ``config/calendar.yaml`` lives in the repo (git canonique, ADR 0007) and
  is mounted read-only into the container - same pattern as
  thresholds/inventory.
- Read ONCE at startup, never reloaded: a revision = ``docker restart``.
  Missing or invalid file = clear boot failure.
- The knowledge doc (``docs/knowledge/``) stays the primary source: this
  file is the typed extraction the rules consume, every block cites its
  section. Fragile values carry ``fragile`` markers (knowledge § 3.2) -
  they change no computation, the message wording carries the caveat.
- Month-based windows are evaluated on the service clock's date (UTC, same
  as snapshots); windows are full months, a one-day drift around month
  edges is accepted.
- Watering has no window: two rhythms (croissance / repos). The transition
  month (October) uses the repos rhythm - the reduction starts there
  (knowledge § 2: "transition: octobre (diminution)"). Resolved in the
  loader, not in the data.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CALENDAR_PATH = Path("config/calendar.yaml")

SAISON_CROISSANCE = "croissance"
SAISON_TRANSITION = "transition"
SAISON_REPOS = "repos"
_SAISONS = (SAISON_CROISSANCE, SAISON_TRANSITION, SAISON_REPOS)
_FREQUENCE_SAISONS = (SAISON_CROISSANCE, SAISON_REPOS)
_ACTIONS = ("rempotage", "taille", "bouturage")
_GROUPS = frozenset("ABCDE")


@dataclass(frozen=True)
class Window:
    """One action's seasonal window: default months + per-species overrides.

    Exceptions exist only where the knowledge doc states them explicitly
    (verdict #26): an undocumented species follows the default.
    """

    action: str
    defaut: tuple[int, ...]
    exceptions: dict[str, tuple[int, ...]]
    fragile: bool = False

    def months_for(self, espece: str) -> tuple[int, ...]:
        return self.exceptions.get(espece, self.defaut)

    def is_open(self, espece: str, month: int) -> bool:
        return month in self.months_for(espece)


@dataclass(frozen=True)
class Note:
    """One species' punctual guidance: a window + the ready-to-relay text.

    The text lives in the data (French, sourced from the knowledge doc) -
    the guidance rule never composes prose, it picks the sourced sentence.
    """

    espece: str
    fenetre: tuple[int, ...]
    texte: str
    fragile: bool = False


@dataclass(frozen=True)
class Calendar:
    """The loaded calendar with the lookups the rules and alerts consume."""

    saisons: dict[str, tuple[int, ...]]
    fenetres: dict[str, Window]
    engrais_fenetre: tuple[int, ...]
    engrais_frequence_jours: dict[str, int]
    arrosage_frequence_jours: dict[str, dict[str, int]]  # saison -> group -> days
    notes: dict[str, Note]

    def saison_for(self, month: int) -> str:
        for saison in _SAISONS:
            if month in self.saisons[saison]:
                return saison
        raise ValueError(
            f"month {month} belongs to no saison - the loader partitions 1-12, "
            "this cannot happen on a loaded Calendar"
        )

    def arrosage_jours(self, groupe: str, month: int) -> int:
        """Days between two waterings: group x saison, transition -> repos."""
        saison = self.saison_for(month)
        if saison == SAISON_TRANSITION:
            saison = SAISON_REPOS
        return self.arrosage_frequence_jours[saison][groupe]

    def engrais_jours(self, groupe: str) -> int:
        return self.engrais_frequence_jours[groupe]

    def engrais_ouvert(self, month: int, plant: Any = None) -> bool:
        """Engrais window: the plant's fiche window first (ADR 0009)."""
        propre = getattr(plant, "fenetres", {}).get("engrais")
        return month in (propre if propre else self.engrais_fenetre)

    def window_for(self, action: str, plant: Any) -> Window:
        """The action window for one plant: its fiche's months override the
        calendar's default and species exceptions (ADR 0009)."""
        propre = getattr(plant, "fenetres", {}).get(action)
        base = self.fenetres[action]
        if not propre:
            return base
        return Window(action=action, defaut=tuple(propre), exceptions={}, fragile=False)

    def note_for(self, plant: Any) -> "Note | None":
        """The species note: the fiche's guidance first (ADR 0009)."""
        guidance = getattr(plant, "guidance", None)
        if guidance is not None:
            return Note(espece=plant.espece, fenetre=tuple(guidance.fenetre), texte=guidance.texte)
        return self.notes.get(plant.espece)


def _months(value: Any, context: str) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{context} must be a non-empty list of months (1-12)")
    months: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int) or not 1 <= item <= 12:
            raise ValueError(f"{context}: invalid month {item!r} (int in 1-12 required)")
        months.append(item)
    if len(set(months)) != len(months):
        raise ValueError(f"{context}: duplicate months")
    return tuple(months)


def _days(value: Any, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{context} must be a positive integer of days, got {value!r}")
    return value


def _group_days(value: Any, context: str) -> dict[str, int]:
    if not isinstance(value, dict):
        raise ValueError(f"{context} must be a mapping of group to days")
    unknown = set(value) - set(_GROUPS)
    if unknown:
        raise ValueError(
            f"{context}: unknown groups {sorted(unknown)} - groups are A-E (§ 3)"
        )
    missing = _GROUPS - set(value)
    if missing:
        raise ValueError(f"{context}: missing groups {sorted(missing)}")
    return {groupe: _days(value[groupe], f"{context}.{groupe}") for groupe in sorted(value)}


def _window(action: str, value: Any) -> Window:
    context = f"fenetres.{action}"
    if not isinstance(value, dict):
        raise ValueError(f"{context} must be a mapping")
    unknown = set(value) - {"defaut", "exceptions", "fragile"}
    if unknown:
        raise ValueError(f"{context}: unknown keys {sorted(unknown)}")
    exceptions_raw = value.get("exceptions") or {}
    if not isinstance(exceptions_raw, dict):
        raise ValueError(f"{context}.exceptions must be a mapping of species to months")
    exceptions = {
        espece: _months(months, f"{context}.exceptions[{espece}]")
        for espece, months in exceptions_raw.items()
    }
    fragile = value.get("fragile", False)
    if not isinstance(fragile, bool):
        raise ValueError(f"{context}.fragile must be a boolean")
    return Window(
        action=action,
        defaut=_months(value.get("defaut"), f"{context}.defaut"),
        exceptions=exceptions,
        fragile=fragile,
    )


def _note(espece: str, value: Any) -> Note:
    context = f"notes[{espece}]"
    if not isinstance(value, dict):
        raise ValueError(f"{context} must be a mapping")
    unknown = set(value) - {"fenetre", "texte", "fragile"}
    if unknown:
        raise ValueError(f"{context}: unknown keys {sorted(unknown)}")
    fragile = value.get("fragile", False)
    if not isinstance(fragile, bool):
        raise ValueError(f"{context}.fragile must be a boolean")
    texte = value.get("texte")
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError(f"{context}.texte must be a non-empty string")
    return Note(
        espece=espece,
        fenetre=_months(value.get("fenetre"), f"{context}.fenetre"),
        texte=texte.strip(),
        fragile=fragile,
    )


def _calendar(raw: dict[str, Any]) -> Calendar:
    unknown = set(raw) - {"saisons", "fenetres", "engrais", "arrosage", "notes"}
    if unknown:
        raise ValueError(f"unknown top-level keys {sorted(unknown)}")

    saisons_raw = raw.get("saisons")
    if not isinstance(saisons_raw, dict):
        raise ValueError("a 'saisons' mapping is required")
    unknown_saisons = set(saisons_raw) - set(_SAISONS)
    if unknown_saisons:
        raise ValueError(f"saisons: unknown keys {sorted(unknown_saisons)}")
    saisons = {
        saison: _months(saisons_raw.get(saison), f"saisons.{saison}")
        for saison in _SAISONS
    }
    seen: set[int] = set()
    for saison, months in saisons.items():
        overlap = seen & set(months)
        if overlap:
            raise ValueError(
                f"saisons: month(s) {sorted(overlap)} appear in several saisons"
            )
        seen |= set(months)
    if seen != set(range(1, 13)):
        raise ValueError("saisons must cover exactly the months 1-12")

    fenetres_raw = raw.get("fenetres")
    if not isinstance(fenetres_raw, dict):
        raise ValueError("a 'fenetres' mapping is required")
    unknown_actions = set(fenetres_raw) - set(_ACTIONS)
    if unknown_actions:
        raise ValueError(f"fenetres: unknown actions {sorted(unknown_actions)}")
    missing_actions = set(_ACTIONS) - set(fenetres_raw)
    if missing_actions:
        raise ValueError(f"fenetres: missing actions {sorted(missing_actions)}")
    fenetres = {action: _window(action, fenetres_raw[action]) for action in _ACTIONS}

    engrais_raw = raw.get("engrais")
    if not isinstance(engrais_raw, dict):
        raise ValueError("an 'engrais' mapping is required")
    unknown_engrais = set(engrais_raw) - {"fenetre", "frequence_jours", "fragile"}
    if unknown_engrais:
        raise ValueError(f"engrais: unknown keys {sorted(unknown_engrais)}")
    fragile_engrais = engrais_raw.get("fragile", False)
    if not isinstance(fragile_engrais, bool):
        raise ValueError("engrais.fragile must be a boolean")

    arrosage_raw = raw.get("arrosage")
    if not isinstance(arrosage_raw, dict):
        raise ValueError("an 'arrosage' mapping is required")
    unknown_arrosage = set(arrosage_raw) - {"frequence_jours", "fragile"}
    if unknown_arrosage:
        raise ValueError(f"arrosage: unknown keys {sorted(unknown_arrosage)}")
    fragile_arrosage = arrosage_raw.get("fragile", False)
    if not isinstance(fragile_arrosage, bool):
        raise ValueError("arrosage.fragile must be a boolean")
    frequencies_raw = arrosage_raw.get("frequence_jours")
    if not isinstance(frequencies_raw, dict):
        raise ValueError("arrosage.frequence_jours must be a mapping")
    unknown_rhythms = set(frequencies_raw) - set(_FREQUENCE_SAISONS)
    if unknown_rhythms:
        raise ValueError(
            f"arrosage.frequence_jours: unknown saisons {sorted(unknown_rhythms)} "
            f"(watering knows only {list(_FREQUENCE_SAISONS)})"
        )
    missing_rhythms = set(_FREQUENCE_SAISONS) - set(frequencies_raw)
    if missing_rhythms:
        raise ValueError(f"arrosage.frequence_jours: missing saisons {sorted(missing_rhythms)}")
    arrosage_frequencies = {
        saison: _group_days(frequencies_raw[saison], f"arrosage.frequence_jours.{saison}")
        for saison in _FREQUENCE_SAISONS
    }

    notes_raw = raw.get("notes") or {}
    if not isinstance(notes_raw, dict):
        raise ValueError("'notes' must be a mapping of species to note")
    notes = {espece: _note(espece, value) for espece, value in notes_raw.items()}

    return Calendar(
        saisons=saisons,
        fenetres=fenetres,
        engrais_fenetre=_months(engrais_raw.get("fenetre"), "engrais.fenetre"),
        engrais_frequence_jours=_group_days(
            engrais_raw.get("frequence_jours"), "engrais.frequence_jours"
        ),
        arrosage_frequence_jours=arrosage_frequencies,
        notes=notes,
    )


def load_calendar(path: Path = DEFAULT_CALENDAR_PATH) -> Calendar:
    """Load and validate the calendar file; SystemExit with a clear message.

    Same spirit as ``load_thresholds``/``load_inventory``: data-only, read
    once, loud failures (verdict #26).
    """
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(
            f"Calendar file not found: {path} - the calendar is data (issue #26), "
            "the service refuses to start without it."
        ) from exc
    except yaml.YAMLError as exc:
        raise SystemExit(f"Calendar file {path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise SystemExit(f"Calendar file {path} must contain a mapping.")

    try:
        return _calendar(raw)
    except ValueError as exc:
        raise SystemExit(f"Calendar file {path} is invalid: {exc}") from exc
