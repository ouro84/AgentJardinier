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
from datetime import UTC, date, datetime
from typing import Any

logger = logging.getLogger(__name__)

CYCLE_HA = "cycle_ha"
CASCADE_LLM = "cascade_llm"
REVEIL_HERMES = "reveil_hermes"
DEMARRAGE = "demarrage"
TYPES_APP = (CYCLE_HA, CASCADE_LLM, REVEIL_HERMES, DEMARRAGE)
DECLARE = "declare"
CANAUX_DECLARATION = ("ui", "hermes")
DETAIL_MAX = 500


class IncidentError(ValueError):
    """A declared Incident that breaks the ADR 0011 rules."""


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


def _survenu(valeur: str | None, now: datetime) -> datetime:
    if valeur is None or not valeur.strip():
        return now
    texte = valeur.strip()
    try:
        if len(texte) == 10:
            jour = date.fromisoformat(texte)
            instant = datetime(jour.year, jour.month, jour.day, tzinfo=UTC)
        else:
            instant = datetime.fromisoformat(texte.replace("Z", "+00:00"))
            if instant.tzinfo is None:
                instant = instant.replace(tzinfo=UTC)
    except ValueError as exc:
        raise IncidentError(
            f"date illisible : {valeur!r} (attendu AAAA-MM-JJ ou un instant ISO)"
        ) from exc
    if instant > now:
        raise IncidentError("un Incident ne peut pas survenir dans le futur")
    return instant


def declarer(
    store: Any,
    detail: str,
    canal: str,
    survenu_le: str | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Record an Incident declared by Arnaud (UI or Hermes); validated, may raise."""
    now = (now or datetime.now(UTC)).astimezone(UTC)
    texte = (detail or "").strip()
    if not texte:
        raise IncidentError("la description est obligatoire : ce qui s'est passé")
    if len(texte) > DETAIL_MAX:
        raise IncidentError(f"description trop longue ({len(texte)} caractères, {DETAIL_MAX} au plus)")
    if canal not in CANAUX_DECLARATION:
        raise IncidentError(f"canal inconnu '{canal}' (attendu un de {CANAUX_DECLARATION})")
    instant = _survenu(survenu_le, now).astimezone(UTC).isoformat()
    incident_id = store.create_incident(
        type_=DECLARE,
        source="arnaud",
        canal=canal,
        detail=texte,
        survenu_le=instant,
        enregistre_le=now.isoformat(),
    )
    return {
        "id": incident_id,
        "type": DECLARE,
        "source": "arnaud",
        "canal": canal,
        "detail": texte,
        "survenu_le": instant,
        "enregistre_le": now.isoformat(),
    }
