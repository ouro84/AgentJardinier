"""Frozen evaluation export: the material the verdict cites (ADR 0011, #23).

``python -m agentjardinier export-evaluation`` (inside the container) writes
``data/exports/evaluation-<UTC instant>.json`` and its ``.sha256``: the S1-S4
payload (S2 dossiers included), the confirmed S4 cases with the prompt and
factors of their Conseil, the period's Incidents and the LLM cost summary.

The export holds household data (texts, prompts, measures): it stays on
the KNAS volume, never in the repo. Run at the end + 7 days, it is frozen:
any Notation or confirmation posted later is ignored by the payload. It is
also run at the interim reviews (M+1, M+2).
"""

import hashlib
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from agentjardinier import __version__
from agentjardinier.evaluation import evaluation_payload

EXPORT_DIR = Path("data/exports")  # compose mounts ./data at /app/data


class ExportError(RuntimeError):
    """The export cannot be produced (period not started)."""


def _cas_detailles(store: Any, cas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    detailles = []
    for entree in cas:
        conseil = store.advice_by_id(int(entree["ref"][1:])) or {}
        detailles.append(
            {
                **entree,
                "texte": conseil.get("texte"),
                "prompt": conseil.get("prompt"),
                "facteurs": conseil.get("facteurs"),
            }
        )
    return detailles


def exporter(store: Any, debut: date | None, now: datetime, dossier: Path) -> tuple[Path, str]:
    """Write the frozen export; return its path and sha256 hex digest."""
    payload = evaluation_payload(store, debut, now)
    if payload["statut"] == "non_demarree":
        raise ExportError("Période d'évaluation non démarrée : EVALUATION_START absent.")
    fin = payload["fin"]
    incidents = [i for i in store.incidents_since(payload["debut"]) if i["survenu_le"] < fin]
    document = {
        "genere_le": now.isoformat(),
        "version": __version__,
        "evaluation": payload,
        "cas_s4": _cas_detailles(store, payload["s4"]["cas"]),
        "incidents": incidents,
    }
    contenu = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    empreinte = hashlib.sha256(contenu).hexdigest()
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"evaluation-{now.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
    chemin.write_bytes(contenu)
    (dossier / f"{chemin.name}.sha256").write_text(f"{empreinte}  {chemin.name}\n", encoding="utf-8")
    return chemin, empreinte


def cli() -> int:
    """Entry point of ``python -m agentjardinier export-evaluation``."""
    from agentjardinier.db import SqliteSnapshotStore
    from agentjardinier.main import DATABASE_PATH
    from agentjardinier.settings import load_settings

    settings = load_settings()
    store = SqliteSnapshotStore(DATABASE_PATH)
    try:
        chemin, empreinte = exporter(store, settings.evaluation_start, datetime.now(UTC), EXPORT_DIR)
    except ExportError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"{chemin}\nsha256 {empreinte}")
    return 0
