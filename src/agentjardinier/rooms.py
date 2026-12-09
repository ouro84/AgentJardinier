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

Outdoor rooms (ADR 0014) are a third kind: ``exterieur: true``, no plan
position, no windows. Their climate is the weather Source's current
temperature (never humidity: outdoors it is not a State). They are split in
Zones (exposure, shelter, an uncalibrated temperature offset); a plant sees
its room's temperature plus its Zone offset (``plant_row``).
"""

import math
import re
from dataclasses import dataclass, field, replace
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


ABRIS = ("decouvert", "abrite", "sous_abri")


@dataclass(frozen=True)
class Zone:
    """A named part of an outdoor room (ADR 0014)."""

    id: str
    label: str
    exposition: str | None = None  # free text: "plein sud", "ombre"...
    abri: str = "decouvert"  # one of ABRIS; "sous_abri" = rain does not count
    decalage_degc: float = 0.0  # uncalibrated; added to the room temperature


@dataclass(frozen=True)
class Room:
    id: str
    label: str
    # plan units (any scale: weights only use ratios of distances); None for
    # an outdoor room, which has no position on the house plan.
    x: float | None = None
    y: float | None = None
    fenetres: tuple[float, ...] = ()  # outward azimuths of glazed walls, deg
    exterieur: bool = False
    zones: tuple[Zone, ...] = ()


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
    return any(
        r.id == room_id and not r.exterieur and room_id not in _MEASURED_IDS
        for r in _registry.rooms
    )


def is_outdoor(room_id: str) -> bool:
    return any(r.id == room_id and r.exterieur for r in _registry.rooms)


def outdoor_rooms() -> tuple[Room, ...]:
    return tuple(r for r in _registry.rooms if r.exterieur)


def zone_by_id(zone_id: str | None) -> tuple[Room, Zone] | None:
    """The outdoor room and Zone a zone id designates, or None."""
    if zone_id is None:
        return None
    for room in _registry.rooms:
        for zone in room.zones:
            if zone.id == zone_id:
                return room, zone
    return None


def room_label(room_id: str) -> str:
    for room in _registry.rooms:
        if room.id == room_id:
            return room.label
    for source in SOURCES:
        if source.entity_id == room_id:
            return source.label
    return room_id


def estimated_rooms() -> tuple[Room, ...]:
    return tuple(
        r for r in _registry.rooms if r.id not in _MEASURED_IDS and not r.exterieur
    )


def _number(raw: Any, name: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{name} must be a number, got {raw!r}")
    return float(raw)


def _zone(raw: Any, where: str) -> Zone:
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a mapping")
    unknown = set(raw) - {"id", "label", "exposition", "abri", "decalage_degc"}
    if unknown:
        raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
    zone_id = raw.get("id")
    if not isinstance(zone_id, str) or _ID_PATTERN.fullmatch(zone_id) is None:
        raise ValueError(f"{where}: 'id' must be a snake_case slug, got {zone_id!r}")
    label = raw.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{where}: 'label' is required")
    exposition = raw.get("exposition")
    if exposition is not None and (
        not isinstance(exposition, str) or not exposition.strip()
    ):
        raise ValueError(f"{where}: 'exposition' must be a non-empty string")
    abri = raw.get("abri", "decouvert")
    if abri not in ABRIS:
        raise ValueError(f"{where}: 'abri' must be one of {list(ABRIS)}, got {abri!r}")
    return Zone(
        id=zone_id,
        label=label.strip(),
        exposition=None if exposition is None else exposition.strip(),
        abri=abri,
        decalage_degc=_number(raw.get("decalage_degc", 0.0), f"{where}.decalage_degc"),
    )


def _outdoor_room(raw: dict[str, Any], where: str) -> Room:
    forbidden = {"x", "y", "fenetres"} & set(raw)
    if forbidden:
        raise ValueError(
            f"{where}: an outdoor room has no {sorted(forbidden)} (ADR 0014)"
        )
    room_id = raw.get("id")
    if not isinstance(room_id, str) or _ID_PATTERN.fullmatch(room_id) is None:
        raise ValueError(
            f"{where}: an outdoor room 'id' must be a snake_case slug, got {room_id!r}"
        )
    label = raw.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{where}: 'label' is required")
    zones_raw = raw.get("zones") or []
    if not isinstance(zones_raw, list):
        raise ValueError(f"{where}: 'zones' must be a list")
    zones = tuple(_zone(item, f"{where}.zones[{i}]") for i, item in enumerate(zones_raw))
    return Room(id=room_id, label=label.strip(), exterieur=True, zones=zones)


def _room(raw: Any, index: int) -> Room:
    where = f"pieces[{index}]"
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a mapping")
    exterieur = raw.get("exterieur", False)
    if not isinstance(exterieur, bool):
        raise ValueError(f"{where}: 'exterieur' must be a boolean")
    if exterieur:
        unknown = set(raw) - {"id", "label", "exterieur", "zones", "x", "y", "fenetres"}
        if unknown:
            raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
        return _outdoor_room(raw, where)
    if "zones" in raw:
        raise ValueError(f"{where}: only an outdoor room ('exterieur: true') has zones")
    unknown = set(raw) - {"id", "label", "x", "y", "fenetres", "exterieur"}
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


def _read_plans_extras(plans_path: Path | None) -> tuple[list[Any], list[Any]]:
    """Rooms and zones created from the app, kept in ``plans.yaml`` (ADR 0017)."""
    if plans_path is None:
        return [], []
    try:
        raw = yaml.safe_load(plans_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], []
    except yaml.YAMLError as exc:
        raise SystemExit(f"Plans file {plans_path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        return [], []
    pieces, zones = raw.get("pieces") or [], raw.get("zones") or []
    if not isinstance(pieces, list) or not isinstance(zones, list):
        raise SystemExit(f"Plans file {plans_path}: 'pieces' and 'zones' must be lists")
    return pieces, zones


def _merge_plan_zones(rooms_: tuple[Room, ...], zones_raw: list[Any]) -> tuple[Room, ...]:
    """Append each ``{piece: <outdoor room id>, ...zone fields}`` to its room."""
    extra: dict[str, list[Zone]] = {}
    for i, item in enumerate(zones_raw):
        where = f"zones[{i}]"
        if not isinstance(item, dict):
            raise ValueError(f"{where} must be a mapping")
        fields = {k: v for k, v in item.items() if k != "piece"}
        parent = item.get("piece")
        if not any(r.id == parent and r.exterieur for r in rooms_):
            raise ValueError(f"{where}: 'piece' must be an outdoor room, got {parent!r}")
        extra.setdefault(parent, []).append(_zone(fields, where))
    return tuple(
        replace(r, zones=(*r.zones, *extra.get(r.id, ()))) if r.id in extra else r
        for r in rooms_
    )


def load_rooms(
    path: Path = DEFAULT_ROOMS_PATH, plans_path: Path | None = None
) -> RoomRegistry:
    """Load ``rooms.yaml``. Absent file = no estimated room; invalid = exit.

    ``plans_path`` adds the rooms and zones created from the app, which live in
    ``plans.yaml`` so that ``rooms.yaml`` stays hand-written (ADR 0017).
    """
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
    extra_pieces, extra_zones = _read_plans_extras(plans_path)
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
        rooms = tuple(
            _room(item, i) for i, item in enumerate([*pieces_raw, *extra_pieces])
        )
        rooms = _merge_plan_zones(rooms, extra_zones)
        ids = [room.id for room in rooms]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate room id")
        zone_ids = [zone.id for room in rooms for zone in room.zones]
        if len(set(zone_ids)) != len(zone_ids):
            raise ValueError("duplicate zone id")
        if set(zone_ids) & set(ids):
            raise ValueError("a zone id must not equal a room id")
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


def _outdoor_rows(latest: dict[str, LatestRow], registry: RoomRegistry) -> dict[str, LatestRow]:
    """One row per outdoor room: the weather Source's current temperature.

    No humidity (ADR 0014: not a State outdoors). Absent when the weather
    Source is missing or reports no numeric temperature (never guessed).
    """
    rooms_ = [r for r in registry.rooms if r.exterieur]
    weather = latest.get(_WEATHER_ID)
    if not rooms_ or weather is None or weather[1] in ("unavailable", "unknown"):
        return {}
    temperature = _as_number(weather[2].get("temperature"))
    if temperature is None:
        return {}
    return {
        room.id: (
            weather[0],
            "outdoor",
            {
                "current_temperature": temperature,
                "current_humidity": None,
                "exterieure": True,
            },
        )
        for room in rooms_
    }


def plant_row(latest: dict[str, LatestRow], plant: Any) -> LatestRow | None:
    """The climate row a plant sees: its room's row, plus its Zone offset.

    ``plant`` is duck-typed (``piece``, ``zone``): rooms must not import the
    inventory. The offset (ADR 0014) shifts the temperature only and is
    skipped when the room has no numeric temperature.
    """
    row = latest.get(plant.piece)
    if row is None:
        return None
    found = zone_by_id(getattr(plant, "zone", None))
    if found is None or not found[1].decalage_degc:
        return row
    temperature = _as_number(row[2].get("current_temperature"))
    if temperature is None:
        return row
    attributes = dict(row[2])
    attributes["current_temperature"] = round(temperature + found[1].decalage_degc, 1)
    return (row[0], row[1], attributes)


def latest_with_estimates(
    latest: dict[str, LatestRow], registry: RoomRegistry | None = None
) -> dict[str, LatestRow]:
    """``latest`` plus a synthetic row per estimated and per outdoor room (never overwrites)."""
    registry = registry if registry is not None else _registry
    out = {**latest, **_outdoor_rows(latest, registry)}
    estimated = [
        r for r in registry.rooms if r.id not in _MEASURED_IDS and not r.exterieur
    ]
    if not estimated:
        return out
    readings = _measured_readings(latest, registry)
    if not readings:
        return out
    sun = _sun(latest)
    horodatage = max(reading[3] for reading in readings)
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
