"""Rooms registry and estimated climate for rooms without a thermostat.

A Pièce is a place in the house where plants live. Four of them carry a
measured Airzone thermostat (their id IS the climate entity_id, ``SOURCES``);
the others have no sensor and get an *estimated* climate derived from the
measured ones, so the Boucle (States, alerts, advice) covers every plant.

The geometry lives in ``config/rooms.yaml`` (plan units, window azimuths).
The estimate is derived at read time and never stored (same rule as the
States): ``latest_with_estimates`` adds a synthetic row per estimated room
to the ``{entity_id: (horodatage, state, attributes)}`` mapping the rules
already read, flagged ``estimee: True``.

Model (v1, uncalibrated - see ``docs``/ADR 0013):
- temperature and humidity: inverse-distance weighting of the measured rooms;
- temperature only: a solar term ``soleil_degc * (E_room - E_neighbours)``
  where ``E`` is the sun exposure through the room's windows (sun azimuth and
  elevation from ``sun.sun``, damped by cloud cover). Heating is floor-based,
  so no radiator position enters the model.
"""

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from agentjardinier.sources import SOURCES

DEFAULT_ROOMS_PATH = Path("config/rooms.yaml")

LatestRow = tuple[str, str, dict[str, Any]]

_MEASURED_IDS = frozenset(s.entity_id for s in SOURCES if s.kind == "climate")
_WEATHER_ID = next(s.entity_id for s in SOURCES if s.kind == "weather")
_SUN_ID = "sun.sun"
_ID_PATTERN = re.compile(r"[a-z0-9_]+")
# Overcast sky keeps this share of the direct-sun term.
_CLOUD_FLOOR = 0.25


@dataclass(frozen=True)
class Room:
    id: str
    label: str
    x: float  # plan units (any scale: weights only use ratios of distances)
    y: float
    fenetres: tuple[float, ...] = ()  # outward azimuths of glazed walls, deg


@dataclass(frozen=True)
class RoomModel:
    puissance: float = 2.0  # IDW exponent
    soleil_degc: float = 1.0  # deg C per unit of exposure difference


@dataclass(frozen=True)
class RoomRegistry:
    rooms: tuple[Room, ...] = ()
    model: RoomModel = field(default_factory=RoomModel)


EMPTY = RoomRegistry()
_registry: RoomRegistry = EMPTY


def configure(registry: RoomRegistry) -> None:
    """Install the registry the whole app reads (set once at startup)."""
    global _registry
    _registry = registry


def get_registry() -> RoomRegistry:
    return _registry


def known_room_ids() -> frozenset[str]:
    """Every id a plant's ``piece`` or a room threshold may use."""
    return _MEASURED_IDS | {room.id for room in _registry.rooms}


def is_estimated(room_id: str) -> bool:
    return room_id in {r.id for r in _registry.rooms} and room_id not in _MEASURED_IDS


def room_label(room_id: str) -> str:
    for room in _registry.rooms:
        if room.id == room_id:
            return room.label
    for source in SOURCES:
        if source.entity_id == room_id:
            return source.label
    return room_id


def estimated_rooms() -> tuple[Room, ...]:
    return tuple(r for r in _registry.rooms if r.id not in _MEASURED_IDS)


def _number(raw: Any, name: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{name} must be a number, got {raw!r}")
    return float(raw)


def _room(raw: Any, index: int) -> Room:
    where = f"pieces[{index}]"
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a mapping")
    unknown = set(raw) - {"id", "label", "x", "y", "fenetres"}
    if unknown:
        raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
    room_id = raw.get("id")
    if not isinstance(room_id, str):
        raise ValueError(f"{where}: 'id' is required")
    if room_id.startswith("climate."):
        if room_id not in _MEASURED_IDS:
            raise ValueError(
                f"{where}: {room_id!r} is not a measured climate entity_id "
                f"({sorted(_MEASURED_IDS)}); never invent an entity_id"
            )
    elif _ID_PATTERN.fullmatch(room_id) is None:
        raise ValueError(
            f"{where}: 'id' must be a snake_case slug or a measured climate "
            f"entity_id, got {room_id!r}"
        )
    label = raw.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{where}: 'label' is required")
    if "x" not in raw or "y" not in raw:
        raise ValueError(f"{where}: 'x' and 'y' are required")
    fenetres_raw = raw.get("fenetres") or []
    if not isinstance(fenetres_raw, list):
        raise ValueError(f"{where}: 'fenetres' must be a list of azimuths")
    fenetres = []
    for azimuth in fenetres_raw:
        value = _number(azimuth, f"{where}.fenetres")
        if not 0 <= value < 360:
            raise ValueError(f"{where}.fenetres: azimuth must be in [0, 360[")
        fenetres.append(value)
    return Room(
        id=room_id,
        label=label.strip(),
        x=_number(raw["x"], f"{where}.x"),
        y=_number(raw["y"], f"{where}.y"),
        fenetres=tuple(fenetres),
    )


def load_rooms(path: Path = DEFAULT_ROOMS_PATH) -> RoomRegistry:
    """Load ``rooms.yaml``. Absent file = no estimated room; invalid = exit."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return EMPTY
    except yaml.YAMLError as exc:
        raise SystemExit(f"Rooms file {path} is not valid YAML: {exc}") from exc
    if raw is None:
        return EMPTY
    if not isinstance(raw, dict):
        raise SystemExit(f"Rooms file {path} must contain a mapping.")
    try:
        model_raw = raw.get("modele") or {}
        if not isinstance(model_raw, dict):
            raise ValueError("'modele' must be a mapping")
        defaults = RoomModel()
        model = RoomModel(
            puissance=_number(
                model_raw.get("puissance", defaults.puissance), "modele.puissance"
            ),
            soleil_degc=_number(
                model_raw.get("soleil_degc", defaults.soleil_degc),
                "modele.soleil_degc",
            ),
        )
        if model.puissance <= 0:
            raise ValueError("modele.puissance must be > 0")
        if model.soleil_degc < 0:
            raise ValueError("modele.soleil_degc must be >= 0")
        pieces_raw = raw.get("pieces") or []
        if not isinstance(pieces_raw, list):
            raise ValueError("'pieces' must be a list")
        rooms = tuple(_room(item, i) for i, item in enumerate(pieces_raw))
        ids = [room.id for room in rooms]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate room id")
    except ValueError as exc:
        raise SystemExit(f"Rooms file {path} is invalid: {exc}") from exc
    return RoomRegistry(rooms=rooms, model=model)


def _exposure(
    room: Room, sun_azimuth: float, sun_elevation: float, cloud_share: float
) -> float:
    """Sun exposure through the room's windows (0 = none, ~1 per full-on window)."""
    height = math.sin(math.radians(sun_elevation))
    if height <= 0:
        return 0.0
    facing = sum(
        max(0.0, math.cos(math.radians(sun_azimuth - azimuth)))
        for azimuth in room.fenetres
    )
    return facing * height * cloud_share


def _sun(latest: dict[str, LatestRow]) -> tuple[float, float, float] | None:
    row = latest.get(_SUN_ID)
    if row is None:
        return None
    attributes = row[2]
    azimuth, elevation = attributes.get("azimuth"), attributes.get("elevation")
    if not all(
        isinstance(v, (int, float)) and not isinstance(v, bool)
        for v in (azimuth, elevation)
    ):
        return None
    cloud = 0.0
    weather = latest.get(_WEATHER_ID)
    if weather is not None:
        raw = weather[2].get("cloud_coverage")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            cloud = min(max(float(raw), 0.0), 100.0)
    cloud_share = 1.0 - (1.0 - _CLOUD_FLOOR) * cloud / 100.0
    return float(azimuth), float(elevation), cloud_share


def _measured_readings(
    latest: dict[str, LatestRow], registry: RoomRegistry
) -> list[tuple[Room, float | None, float | None, str]]:
    readings = []
    for room in registry.rooms:
        if room.id not in _MEASURED_IDS:
            continue
        row = latest.get(room.id)
        if row is None or row[1] in ("unavailable", "unknown"):
            continue
        temperature = _as_number(row[2].get("current_temperature"))
        humidity = _as_number(row[2].get("current_humidity"))
        if temperature is None and humidity is None:
            continue
        readings.append((room, temperature, humidity, row[0]))
    return readings


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _weighted(
    room: Room,
    values: list[tuple[Room, float]],
    power: float,
) -> float | None:
    if not values:
        return None
    total = weighted = 0.0
    for other, value in values:
        distance = math.hypot(room.x - other.x, room.y - other.y)
        weight = 1.0 / max(distance, 1e-6) ** power
        total += weight
        weighted += weight * value
    return weighted / total


def latest_with_estimates(
    latest: dict[str, LatestRow], registry: RoomRegistry | None = None
) -> dict[str, LatestRow]:
    """``latest`` plus one synthetic row per estimated room (never overwrites)."""
    registry = registry if registry is not None else _registry
    estimated = [r for r in registry.rooms if r.id not in _MEASURED_IDS]
    if not estimated:
        return latest
    readings = _measured_readings(latest, registry)
    if not readings:
        return latest
    sun = _sun(latest)
    horodatage = max(reading[3] for reading in readings)
    out = dict(latest)
    for room in estimated:
        temps = [(r, t) for r, t, _h, _ts in readings if t is not None]
        hums = [(r, h) for r, _t, h, _ts in readings if h is not None]
        temperature = _weighted(room, temps, registry.model.puissance)
        humidity = _weighted(room, hums, registry.model.puissance)
        if temperature is not None and sun is not None:
            azimuth, elevation, cloud_share = sun
            own = _exposure(room, azimuth, elevation, cloud_share)
            neighbours = _weighted(
                room,
                [(r, _exposure(r, azimuth, elevation, cloud_share)) for r, _ in temps],
                registry.model.puissance,
            )
            temperature += registry.model.soleil_degc * (own - (neighbours or 0.0))
        if temperature is None and humidity is None:
            continue
        out[room.id] = (
            horodatage,
            "estimated",
            {
                "current_temperature": None
                if temperature is None
                else round(temperature, 1),
                "current_humidity": None if humidity is None else round(humidity, 1),
                "estimee": True,
            },
        )
    return out
