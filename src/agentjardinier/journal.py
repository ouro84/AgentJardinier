"""Relevance journal rules (ADR 0010, issue #22): what a Notation is.

Locked verdict (grilling 2026-11-30, ADR 0010):

- Two families of rated items: pushed Sollicitations (``sollicitations_log``)
  and Conseils asked by Arnaud (``advice_log``). One Notation per item,
  append-only, the latest wins.
- A third family, the Avis de l'expert (ADR 0012), is rated the same way but
  stays outside S1-S4 and the coverage for the current period; Hermes never
  reads its reference (``parse_reference`` stays S / C).
- Three levels: pertinent, non pertinent, dangereux. Dangereux needs a
  motif and counts as non pertinent for S1; it blocks nothing live.
- Two channels: the UI (E7) and Hermes (tool ``rate``), recorded with the
  Notation.
- "Actionnable" (S3) is deduced at push time, per type: every family
  carrying an action is; the weekly recap only when it carries its Conseil.
"""

import re
from typing import Any

CIBLES = ("sollicitation", "conseil", "avis")  # avis: ADR 0012, outside S1-S4
NOTES = ("pertinent", "non_pertinent", "dangereux")
CANAUX = ("ui", "hermes")

# Pushed families that always carry an action (ADR 0010, S3).
_ACTIONABLE_TYPES = frozenset({"alerte_etat", "retard", "consigne_meteo", "guidance"})


class JournalError(ValueError):
    """A Notation that breaks the ADR 0010 rules."""


def is_actionable(type_: str, *, conseil_inclus: bool = False) -> bool:
    """S3 flag of a pushed Sollicitation, deduced at push time."""
    if type_ == "recap":
        return conseil_inclus
    return type_ in _ACTIONABLE_TYPES


def validate_notation(cible: str, note: str, motif: str | None, canal: str) -> None:
    """Raise JournalError unless the Notation follows ADR 0010."""
    if cible not in CIBLES:
        raise JournalError(f"unknown target '{cible}' (expected one of {CIBLES})")
    if note not in NOTES:
        raise JournalError(f"unknown note '{note}' (expected one of {NOTES})")
    if canal not in CANAUX:
        raise JournalError(f"unknown channel '{canal}' (expected one of {CANAUX})")
    if note == "dangereux" and not (motif or "").strip():
        raise JournalError("a 'dangereux' Notation needs a motif")


class JournalNotFound(LookupError):
    """The rated item (or the confirmed Conseil) does not exist."""


_PREFIXES = {"sollicitation": "S", "conseil": "C", "avis": "A"}


def reference(cible: str, cible_id: int) -> str:
    """The short reference ending every text served to Hermes (ADR 0010)."""
    return f"{_PREFIXES[cible]}{cible_id}"


def avec_reference(texte: str, cible: str, cible_id: int) -> str:
    """The relayed text: the journaled text plus its reference line."""
    return f"{texte}\nréf. {reference(cible, cible_id)}"


_REFERENCE = re.compile(r"^\s*(?:r[ée]f\.?\s*)?([SsCc])\s*(\d+)\s*$")


def parse_reference(texte: str) -> tuple[str, int]:
    """``S412`` / ``réf. C87`` -> (cible, id); anything else is refused.

    Hermes reads the reference in the message Arnaud answers; it never
    guesses the item (ADR 0010).
    """
    match = _REFERENCE.match(texte or "")
    if match is None:
        raise JournalError(
            f"référence illisible : {texte!r} (attendu S<nombre> pour une"
            " Sollicitation ou C<nombre> pour un Conseil)"
        )
    cible = "sollicitation" if match.group(1).upper() == "S" else "conseil"
    return cible, int(match.group(2))


def noter(
    store: Any,
    cible: str,
    cible_id: int,
    note: str,
    motif: str | None,
    canal: str,
    notee_le: str,
) -> dict[str, Any]:
    """The one rating entry point, shared by the UI endpoint and Hermes.

    Raises JournalNotFound on an unknown item, JournalError when the
    Notation breaks ADR 0010 (including a Conseil that is not an asked one:
    the recap's Conseil is rated with the recap).
    """
    validate_notation(cible, note, motif, canal)
    if cible == "conseil":
        conseil = store.advice_by_id(cible_id)
        if conseil is None:
            raise JournalNotFound(f"Conseil C{cible_id} inconnu")
        if conseil["origine"] != "demande":
            raise JournalError(
                "ce Conseil vient du récap : il se note avec le récap, pas à part"
            )
    elif not store.item_exists(cible, cible_id):
        nom = "Avis" if cible == "avis" else "Sollicitation"
        raise JournalNotFound(f"{nom} {reference(cible, cible_id)} inconnu(e)")
    notation_id = store.create_notation(cible, cible_id, note, motif, canal, notee_le)
    return {
        "id": notation_id,
        "cible": cible,
        "cible_id": cible_id,
        "ref": reference(cible, cible_id),
        "note": note,
        "motif": motif.strip() if motif and motif.strip() else None,
        "canal": canal,
        "notee_le": notee_le,
    }


def confirmer_cas(store: Any, conseil_id: int, raison: str, confirme_le: str) -> dict[str, Any]:
    """Confirm a multi-factor candidate (S4) with Arnaud's reason."""
    from agentjardinier.facteurs import is_candidate

    conseil = store.advice_by_id(conseil_id)
    if conseil is None:
        raise JournalNotFound(f"Conseil C{conseil_id} inconnu")
    if not is_candidate(conseil["facteurs"] or {}):
        raise JournalError(
            "ce Conseil n'est pas un candidat multi-facteur"
            " (aucune plante avec au moins deux familles actives)"
        )
    if not raison.strip():
        raise JournalError("la raison est obligatoire : pourquoi une règle HA ne l'aurait pas produit")
    cas_id = store.create_cas(conseil_id, raison.strip(), confirme_le)
    return {"id": cas_id, "conseil_id": conseil_id, "raison": raison.strip(), "confirme_le": confirme_le}
