"""Container entrypoint: ``python -m agentjardinier`` (or ``agentjardinier``)."""

import uvicorn

from agentjardinier.app import create_app
from agentjardinier.settings import load_settings


def main() -> None:
    # Fails fast with a clear message per missing/invalid key (issue #4).
    settings = load_settings()
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
