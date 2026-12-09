"""Container entrypoint: ``python -m agentjardinier`` (or ``agentjardinier``)."""

from pathlib import Path

import uvicorn

from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaClient
from agentjardinier.inventory import load_inventory
from agentjardinier.plans import load_plans
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.illustrations import (
    CloudflareGenerator,
    IllustrationService,
    IllustrationStore,
)
from agentjardinier.rooms import configure as configure_rooms
from agentjardinier.rooms import load_rooms
from agentjardinier.thresholds import load_thresholds

DATABASE_PATH = Path("data/agentjardinier.db")  # compose mounts ./data at /app/data
THRESHOLDS_PATH = Path("config/thresholds.yaml")  # compose mounts ./config
INVENTORY_PATH = Path("config/inventory.yaml")  # writable since M3 (grilling Q1)
CALENDAR_PATH = Path("config/calendar.yaml")  # same mount (issue #26)
ILLUSTRATIONS_PATH = Path("data/illustrations")  # in the data volume
ROOMS_PATH = Path("config/rooms.yaml")  # rooms without a thermostat (ADR 0013)
PLANS_PATH = Path("config/plans.yaml")  # house and garden plans (ADR 0017)


def main() -> None:
    # Fails fast with a clear message per missing/invalid key (issue #4).
    settings = load_settings()
    runtime = RuntimeStatus()

    store = SqliteSnapshotStore(DATABASE_PATH)
    try:
        store.migrate()  # alembic upgrade head at boot (issue #7)
    except Exception as exc:  # noqa: BLE001 - clear boot failure, not a crash-loop
        raise SystemExit(
            f"Database init failed ({exc}); refusing to start. "
            "Check the data/ volume and its permissions."
        ) from exc
    runtime.database = "ok"

    # The rooms registry is data too and must load BEFORE the thresholds and
    # the inventory, which validate their room keys against it. A missing
    # file means no estimated room; an invalid one exits with a clear message.
    configure_rooms(load_rooms(ROOMS_PATH, PLANS_PATH))
    plans = load_plans(PLANS_PATH)  # shapes reference the registry just loaded

    # Thresholds are data, read once at startup (issue #6, arbitrage 1);
    # load_thresholds exits with a clear message if the file is missing/broken.
    thresholds = load_thresholds(THRESHOLDS_PATH)
    runtime.thresholds = "loaded"

    # The inventory is data too (ADR 0007, issue #9): read once at startup,
    # fail-fast with a clear message. Since M3 (grilling Q1, 2026-11-20)
    # reloads happen through the UI write path: the form validates, writes
    # the mounted file atomically and swaps the live object - no restart.
    inventory = load_inventory(INVENTORY_PATH)
    runtime.inventory = "loaded"

    # The calendar is data (issue #26, verdict 2026-11-19): same read-once,
    # fail-fast pattern; a revision applies on docker restart.
    calendar = load_calendar(CALENDAR_PATH)
    runtime.calendar = "loaded"

    client = HaClient(settings.ha_base_url, settings.ha_token)
    polling_loop = PollingLoop(
        client=client,
        store=store,
        runtime=runtime,
        retention_days=settings.retention_days,
        meteo=thresholds.meteo,
    )
    # Species illustrations: optional, off without the Cloudflare credentials
    # (the UI then keeps its built-in SVG).
    generator = None
    if settings.cloudflare_account_id and settings.cloudflare_api_token:
        generator = CloudflareGenerator(
            settings.cloudflare_account_id,
            settings.cloudflare_api_token.get_secret_value(),
        )
    illustrations = IllustrationService(IllustrationStore(ILLUSTRATIONS_PATH), generator)
    uvicorn.run(
        create_app(
            settings,
            runtime,
            polling_loop,
            store,
            thresholds,
            inventory,
            calendar,
            inventory_path=INVENTORY_PATH,
            illustrations=illustrations,
            plans=plans,
            plans_path=PLANS_PATH,
            rooms_path=ROOMS_PATH,
        ),
        host="0.0.0.0",
        port=settings.listen_port,
    )


if __name__ == "__main__":
    main()
