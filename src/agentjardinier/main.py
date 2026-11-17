"""Container entrypoint: ``python -m agentjardinier`` (or ``agentjardinier``)."""

from pathlib import Path

import uvicorn

from agentjardinier.app import create_app
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaClient
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

DATABASE_PATH = Path("data/agentjardinier.db")  # compose mounts ./data at /app/data
THRESHOLDS_PATH = Path("config/thresholds.yaml")  # compose mounts ./config read-only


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

    # Thresholds are data, read once at startup (issue #6, arbitrage 1);
    # load_thresholds exits with a clear message if the file is missing/broken.
    thresholds = load_thresholds(THRESHOLDS_PATH)
    runtime.thresholds = "loaded"

    client = HaClient(settings.ha_base_url, settings.ha_token)
    polling_loop = PollingLoop(
        client=client,
        store=store,
        runtime=runtime,
        retention_days=settings.retention_days,
    )
    uvicorn.run(
        create_app(settings, runtime, polling_loop, store, thresholds),
        host="0.0.0.0",
        port=8000,
    )


if __name__ == "__main__":
    main()
