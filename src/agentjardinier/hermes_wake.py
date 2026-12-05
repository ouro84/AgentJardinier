"""The app wakes Hermes when the sourced memory needs him (ADR 0009, #65).

A signed POST to a route of the Hermes webhook platform (same NAS,
loopback): the route fires the Hermes job « documenter les Ébauches »,
which then reads the gaps through MCP. The POST is only a wake-up, carries
no Conseil and is idempotent; a lost one is caught by the daily safety-net
run of the same job.

Signature: Hermes' generic V2 scheme, hex HMAC-SHA256 of
``"<timestamp>.<body>"`` in ``X-Webhook-Signature-V2`` with the epoch
seconds in ``X-Webhook-Timestamp`` (replay-protected).

No URL or secret configured: the wake-up is off (logged), the app runs.
Never raises: a sleeping Hermes must not fail a UI write. A refused or
unreachable wake-up is an Incident (ADR 0011); a wake-up that is off is not.
"""

import hashlib
import hmac
import json
import logging
import threading
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from agentjardinier import incidents
from agentjardinier.settings import Settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5.0


def reveiller(settings: Settings, evenement: str, espece: str, store: Any = None) -> bool:
    """POST one signed wake-up; True when Hermes accepted it."""
    url = settings.hermes_webhook_url
    secret = settings.hermes_webhook_secret
    if not url or secret is None:
        logger.info("Hermes wake-up off (no HERMES_WEBHOOK_URL/SECRET): %s", evenement)
        return False
    body = json.dumps(
        {"evenement": evenement, "espece": espece, "horodatage": datetime.now(UTC).isoformat()},
        ensure_ascii=False,
    ).encode("utf-8")
    timestamp = str(int(time.time()))
    signature = hmac.new(
        secret.get_secret_value().encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    try:
        response = httpx.post(
            url,
            content=body,
            timeout=TIMEOUT_SECONDS,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Timestamp": timestamp,
                "X-Webhook-Signature-V2": signature,
            },
        )
    except httpx.HTTPError as exc:
        logger.warning("Hermes wake-up failed (%s): %s", type(exc).__name__, evenement)
        incidents.enregistrer(
            store, incidents.REVEIL_HERMES, f"{evenement} {espece} : {type(exc).__name__}"
        )
        return False
    if not response.is_success:
        logger.warning("Hermes wake-up refused (HTTP %s): %s", response.status_code, evenement)
        incidents.enregistrer(
            store, incidents.REVEIL_HERMES, f"{evenement} {espece} : HTTP {response.status_code}"
        )
        return False
    return True


def planifier(settings: Settings, evenement: str, espece: str, store: Any = None) -> None:
    """Fire-and-forget: the caller (a UI write, an MCP call) never waits."""
    threading.Thread(
        target=reveiller,
        args=(settings, evenement, espece, store),
        daemon=True,
        name="hermes-wake",
    ).start()
