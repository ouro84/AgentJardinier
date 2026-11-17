"""Climate thresholds: YAML data, never code (PRD F2; arbitrages 1-2).

- ``config/thresholds.yaml`` lives in the repo (git canonique, ADR 0007) and
  is mounted read-only into the container.
- Read ONCE at startup, never reloaded: editing a threshold = ``docker
  restart`` (arbitrage 1). Missing or invalid file = clear boot failure.
- Room keys are measured entity_ids (SPEC fait loi); an unknown room key is
  a boot error, not a silent no-op.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from agentjardinier.sources import SOURCE_ENTITY_IDS

DEFAULT_CONFIG_PATH = Path("config/thresholds.yaml")
_STATE_KEYS = ("air_sec", "air_humide", "froid", "chaud")


@dataclass(frozen=True)
class RoomThresholds:
    """Resolved thresholds for one room; field names are the state contract."""

    air_sec: float
    air_humide: float
    froid: float
    chaud: float


@dataclass(frozen=True)
class Thresholds:
    defaults: RoomThresholds
    overrides: dict[str, RoomThresholds]

    def for_entity(self, entity_id: str) -> RoomThresholds:
        return self.overrides.get(entity_id, self.defaults)


def _number(value: Any, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number, got {value!r}")
    return float(value)


def _room_thresholds(values: dict[str, Any], context: str) -> RoomThresholds:
    missing = [key for key in _STATE_KEYS if key not in values]
    if missing:
        raise ValueError(f"{context}: missing keys {missing}")
    thresholds = RoomThresholds(
        air_sec=_number(values["air_sec"], f"{context}.air_sec"),
        air_humide=_number(values["air_humide"], f"{context}.air_humide"),
        froid=_number(values["froid"], f"{context}.froid"),
        chaud=_number(values["chaud"], f"{context}.chaud"),
    )
    if thresholds.air_sec >= thresholds.air_humide:
        raise ValueError(f"{context}: air_sec must be below air_humide")
    if thresholds.froid >= thresholds.chaud:
        raise ValueError(f"{context}: froid must be below chaud")
    return thresholds


def load_thresholds(path: Path = DEFAULT_CONFIG_PATH) -> Thresholds:
    """Load and validate the thresholds file; SystemExit with a clear message."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(
            f"Thresholds file not found: {path} - thresholds are data (PRD F2), "
            "the service refuses to start without them."
        ) from exc
    except yaml.YAMLError as exc:
        raise SystemExit(f"Thresholds file {path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise SystemExit(f"Thresholds file {path} must contain a mapping.")

    try:
        defaults_raw = raw.get("defaults")
        if not isinstance(defaults_raw, dict):
            raise ValueError("a 'defaults' mapping is required")
        defaults = _room_thresholds(defaults_raw, "defaults")

        overrides_raw = raw.get("rooms") or {}
        if not isinstance(overrides_raw, dict):
            raise ValueError("'rooms' must be a mapping of entity_id to overrides")
        overrides: dict[str, RoomThresholds] = {}
        for entity_id, values in overrides_raw.items():
            if entity_id not in SOURCE_ENTITY_IDS:
                raise ValueError(
                    f"unknown room {entity_id!r}: room keys must be measured "
                    f"entity_ids from SPEC.md ({sorted(SOURCE_ENTITY_IDS)})"
                )
            if not isinstance(values, dict):
                raise ValueError(f"rooms.{entity_id} must be a mapping")
            merged = {**defaults_raw, **values}
            overrides[entity_id] = _room_thresholds(merged, f"rooms.{entity_id}")
        return Thresholds(defaults=defaults, overrides=overrides)
    except ValueError as exc:
        raise SystemExit(f"Thresholds file {path} is invalid: {exc}") from exc
