"""Climate thresholds: YAML data, never code (PRD F2; arbitrages 1-2).

- ``config/thresholds.yaml`` lives in the repo (git canonique, ADR 0007) and
  is mounted read-only into the container.
- Read ONCE at startup, never reloaded: editing a threshold = ``docker
  restart`` (arbitrage 1). Missing or invalid file = clear boot failure.
- Room keys are measured entity_ids (SPEC fait loi); an unknown room key is
  a boot error, not a silent no-op.
- Optional ``meteo`` (gel/canicule, shared by the weather consigne and the
  S4 weather factor) and ``lumiere`` (S4 light factor) sections (ADR 0010
  as amended): their defaults live here so the host copy, outside the
  tarball, boots unchanged.
"""

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from agentjardinier.rooms import is_outdoor, known_room_ids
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
class MeteoThresholds:
    """Outdoor temperature bounds (deg C): the weather consigne and S4 factor.

    Also the horizons and limits of the outdoor forecast States (ADR 0014):
    frost over ``gel_horizon_h``, rain over ``pluie_horizon_h`` (cumulated mm
    at least ``pluie_mm``), wind above ``vent_fort_kmh`` and storm or hail over
    ``vent_horizon_h``. An outdoor plant without any other threshold is cold
    below ``gel`` and hot above ``canicule`` (see ``for_entity``).
    """

    gel: float = 0.0
    canicule: float = 32.0
    gel_horizon_h: int = 48
    pluie_horizon_h: int = 24
    vent_horizon_h: int = 24
    vent_fort_kmh: float = 50.0
    pluie_mm: float = 1.0
    pluie_observee_h: int = 48


@dataclass(frozen=True)
class LumiereThresholds:
    """S4 light factor: minimum share of naturally lit sun-up readings."""

    part_jour_eclairee_min: float = 0.5


@dataclass(frozen=True)
class Thresholds:
    defaults: RoomThresholds
    overrides: dict[str, RoomThresholds]
    meteo: MeteoThresholds = MeteoThresholds()
    lumiere: LumiereThresholds = LumiereThresholds()

    def for_entity(self, entity_id: str) -> RoomThresholds:
        """The room's thresholds: its override, else the defaults.

        An outdoor room without an override is not judged by the indoor
        defaults (15 deg C would make every plant "cold" all winter): it is cold
        below the weather ``gel`` and hot above ``canicule`` (ADR 0014); its
        humidity bounds are never read outdoors.
        """
        override = self.overrides.get(entity_id)
        if override is not None:
            return override
        if is_outdoor(entity_id):
            return replace(self.defaults, froid=self.meteo.gel, chaud=self.meteo.canicule)
        return self.defaults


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


def _meteo(raw: Any) -> MeteoThresholds:
    if raw is None:
        return MeteoThresholds()
    if not isinstance(raw, dict):
        raise ValueError("'meteo' must be a mapping")
    base = MeteoThresholds()
    unknown = set(raw) - {
        "gel",
        "canicule",
        "gel_horizon_h",
        "pluie_horizon_h",
        "vent_horizon_h",
        "vent_fort_kmh",
        "pluie_mm",
        "pluie_observee_h",
    }
    if unknown:
        raise ValueError(f"meteo: unknown keys {sorted(unknown)}")
    meteo = MeteoThresholds(
        gel=_number(raw.get("gel", base.gel), "meteo.gel"),
        canicule=_number(raw.get("canicule", base.canicule), "meteo.canicule"),
        gel_horizon_h=_horizon(raw, "gel_horizon_h", base.gel_horizon_h),
        pluie_horizon_h=_horizon(raw, "pluie_horizon_h", base.pluie_horizon_h),
        vent_horizon_h=_horizon(raw, "vent_horizon_h", base.vent_horizon_h),
        vent_fort_kmh=_number(raw.get("vent_fort_kmh", base.vent_fort_kmh), "meteo.vent_fort_kmh"),
        pluie_mm=_number(raw.get("pluie_mm", base.pluie_mm), "meteo.pluie_mm"),
        pluie_observee_h=_horizon(
            raw, "pluie_observee_h", base.pluie_observee_h, maximum=168
        ),
    )
    if meteo.gel >= meteo.canicule:
        raise ValueError("meteo: gel must be below canicule")
    if meteo.vent_fort_kmh <= 0:
        raise ValueError("meteo.vent_fort_kmh must be > 0")
    if meteo.pluie_mm < 0:
        raise ValueError("meteo.pluie_mm must be >= 0")
    return meteo


def _horizon(raw: dict[str, Any], key: str, default: int, maximum: int = 48) -> int:
    """A horizon in whole hours: the forecast covers 48 h, observed rain 7 days."""
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise ValueError(
            f"meteo.{key} must be a whole number of hours in [1, {maximum}], got {value!r}"
        )
    return value


def _lumiere(raw: Any) -> LumiereThresholds:
    if raw is None:
        return LumiereThresholds()
    if not isinstance(raw, dict):
        raise ValueError("'lumiere' must be a mapping")
    part = _number(
        raw.get("part_jour_eclairee_min", LumiereThresholds().part_jour_eclairee_min),
        "lumiere.part_jour_eclairee_min",
    )
    if not 0 < part <= 1:
        raise ValueError("lumiere.part_jour_eclairee_min must be in ]0, 1]")
    return LumiereThresholds(part_jour_eclairee_min=part)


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
            if entity_id not in SOURCE_ENTITY_IDS | known_room_ids():
                raise ValueError(
                    f"unknown room {entity_id!r}: room keys must be measured "
                    f"entity_ids from SPEC.md or rooms of config/rooms.yaml "
                    f"({sorted(SOURCE_ENTITY_IDS | known_room_ids())})"
                )
            if not isinstance(values, dict):
                raise ValueError(f"rooms.{entity_id} must be a mapping")
            merged = {**defaults_raw, **values}
            overrides[entity_id] = _room_thresholds(merged, f"rooms.{entity_id}")
        return Thresholds(
            defaults=defaults,
            overrides=overrides,
            meteo=_meteo(raw.get("meteo")),
            lumiere=_lumiere(raw.get("lumiere")),
        )
    except ValueError as exc:
        raise SystemExit(f"Thresholds file {path} is invalid: {exc}") from exc
