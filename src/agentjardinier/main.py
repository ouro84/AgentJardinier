"""Container entrypoint: ``python -m agentjardinier`` (or ``agentjardinier``)."""

import uvicorn

from agentjardinier.app import create_app
from agentjardinier.ha_client import HaClient
from agentjardinier.polling import PollingLoop
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.stores import InMemorySnapshotStore


def main() -> None:
    # Fails fast with a clear message per missing/invalid key (issue #4).
    settings = load_settings()
    runtime = RuntimeStatus()
    client = HaClient(settings.ha_base_url, settings.ha_token)
    store = InMemorySnapshotStore()  # replaced by the SQLite store in #7
    polling_loop = PollingLoop(
        client=client,
        store=store,
        runtime=runtime,
        retention_days=settings.retention_days,
    )
    uvicorn.run(create_app(settings, runtime, polling_loop), host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
