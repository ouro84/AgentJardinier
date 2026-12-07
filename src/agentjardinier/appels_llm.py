"""Journal of the app's LLM calls: the verdict's cost material (ADR 0011, #23).

One row per cascade call, served or exhausted: usage, winning link, fallen
links with their reason, tokens when the API reports them, duration. Never
the text, never the photo, never a key. The projected cost is computed in
the verdict document from public prices; no price table lives in the code.

Recording never raises: a cost journal must not fail a Conseil.
"""

import logging
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

CONSEIL_DEMANDE = "conseil_demande"
CONSEIL_RECAP = "conseil_recap"
VISION = "vision"
AVIS_VISION = "avis_vision"  # ADR 0012: observations read on an Avis photo
AVIS_TEXTE = "avis_texte"  # ADR 0012: the Avis text itself


def usage_conseil(origine: str) -> str:
    """The usage of a Conseil from its origin (``demande`` or ``recap``)."""
    return CONSEIL_RECAP if origine == "recap" else CONSEIL_DEMANDE


def enregistrer(store: Any, usage: str, issue: Any, *, now: datetime | None = None) -> None:
    """Journal one call from its result or its ``LlmError`` (both carry a trace)."""
    create = getattr(store, "create_llm_call", None)
    if create is None:
        return
    trace = getattr(issue, "trace", None)
    try:
        create(
            usage=usage,
            maillon=trace.maillon if trace else getattr(issue, "link", None),
            echecs=list(trace.echecs) if trace else [],
            tokens_entree=trace.tokens_entree if trace else None,
            tokens_sortie=trace.tokens_sortie if trace else None,
            duree_ms=trace.duree_ms if trace else None,
            appele_le=(now or datetime.now(UTC)).astimezone(UTC).isoformat(),
        )
    except Exception:  # noqa: BLE001 - never fail a Conseil over its journal
        logger.exception("LLM call (%s) could not be journalled.", usage)
