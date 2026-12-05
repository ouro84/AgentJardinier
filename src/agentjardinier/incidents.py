"""Incidents: failures of the Boucle or its channel (ADR 0011, issue #23).

Append-only journal, the material of the verdict's incidents section. The
app writes four types by itself; Arnaud declares what the app cannot see.

- ``cycle_ha``: HA unavailable after the attempts, token rejected, or an
  unexpected cycle error.
- ``cascade_llm``: no cascade link answered (asked Conseil failed, recap
  deprived of its Conseil).
- ``reveil_hermes``: the signed wake-up POST was refused or unreachable.
- ``demarrage``: the app started (redeploy, NAS reboot) - explains holes.

The unusable camera frame is NOT an incident: it happens every night.
Recording never raises: an incident journal must not fail the Boucle.
"""

import logging
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

CYCLE_HA = "cycle_ha"
CASCADE_LLM = "cascade_llm"
REVEIL_HERMES = "reveil_hermes"
DEMARRAGE = "demarrage"
TYPES_APP = (CYCLE_HA, CASCADE_LLM, REVEIL_HERMES, DEMARRAGE)


def enregistrer(store: Any, type_: str, detail: str, *, now: datetime | None = None) -> None:
    """Append one app-side incident; logs and swallows any failure."""
    create = getattr(store, "create_incident", None)
    if create is None:
        return
    instant = (now or datetime.now(UTC)).astimezone(UTC).isoformat()
    try:
        create(
            type_=type_,
            source="app",
            canal="app",
            detail=detail,
            survenu_le=instant,
            enregistre_le=instant,
        )
    except Exception:  # noqa: BLE001 - never fail the Boucle over its journal
        logger.exception("Incident %s could not be recorded.", type_)
