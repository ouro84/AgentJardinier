"""Leave-one-out validation of the estimated-room model (ADR 0013).

For every polled cycle where the four thermostats answered, hide one
thermostat, estimate its room from the other three and compare with its real
reading. Prints the mean absolute error per ``soleil_degc`` value, so the
orientation term is kept only if it beats plain distance weighting
(``soleil_degc = 0``). Sun rows exist only for cycles polled after ADR 0013;
cycles without one score the distance model only.

Usage: uv run python scripts/validate_rooms.py [data/agentjardinier.db] [config/rooms.yaml]
"""

import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

from agentjardinier.rooms import Room, RoomModel, RoomRegistry, latest_with_estimates, load_rooms

SENSORS = ("climate.salon", "climate.bureau", "climate.ch_bastien", "climate.ch_parents")
ALPHAS = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)


def main() -> None:
    db = Path(sys.argv[1] if len(sys.argv) > 1 else "data/agentjardinier.db")
    base = load_rooms(Path(sys.argv[2] if len(sys.argv) > 2 else "config/rooms.yaml"))
    measured = {room.id: room for room in base.rooms if room.id in SENSORS}
    if len(measured) != len(SENSORS):
        sys.exit("rooms.yaml must declare the four thermostats")

    cycles: dict[str, dict[str, tuple[str, str, dict]]] = defaultdict(dict)
    wanted = (*SENSORS, "sun.sun", "weather.forecast_maison")
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            f"SELECT entity_id, horodatage, state, attributes FROM snapshots "
            f"WHERE entity_id IN ({','.join('?' * len(wanted))})",
            wanted,
        )
        for entity_id, horodatage, state, attributes in rows:
            cycles[horodatage][entity_id] = (horodatage, state, json.loads(attributes))

    errors: dict[float, list[float]] = defaultdict(list)
    with_sun = 0
    for latest in cycles.values():
        if not all(
            sensor in latest and latest[sensor][2].get("current_temperature") is not None
            for sensor in SENSORS
        ):
            continue
        with_sun += "sun.sun" in latest
        for hidden in SENSORS:
            target = measured[hidden]
            probe = Room("probe", "probe", target.x, target.y, target.fenetres)
            others = tuple(room for room in measured.values() if room.id != hidden)
            truth = latest[hidden][2]["current_temperature"]
            visible = {k: v for k, v in latest.items() if k != hidden}
            for alpha in ALPHAS:
                registry = RoomRegistry(
                    (*others, probe), RoomModel(base.model.puissance, alpha)
                )
                estimate = latest_with_estimates(visible, registry)["probe"][2]
                errors[alpha].append(abs(estimate["current_temperature"] - truth))

    if not errors[0.0]:
        sys.exit("no cycle with the four thermostats in this database")
    print(f"{len(errors[0.0])} leave-one-out cases, {with_sun} cycles with sun data")
    print("soleil_degc  MAE (deg C)")
    for alpha in ALPHAS:
        mae = sum(errors[alpha]) / len(errors[alpha])
        print(f"{alpha:11.1f}  {mae:.3f}")
    best = min(ALPHAS, key=lambda a: sum(errors[a]))
    print(f"best soleil_degc: {best}")


if __name__ == "__main__":
    main()
