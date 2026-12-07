"""Avis de l'expert: the deterministic core, no network (issue #110, PR 2).

Arnaud asks a question about one plant, with an optional photo; the agent
answers with an Avis. This module holds what never needs a model:

- the grave-case guard (ingestion, toxicity, animal, child): a fixed message,
  no model is called, the exchange is recorded as ``oriente``;
- the daily ceiling (10 Avis per rolling 24 h) that protects the shared free
  quotas, so a burst of questions cannot starve the weekly recap (S3);
- the thread rules (one thread per plant, 5 exchanges at most);
- the context the Avis reads: Fiche espèce and its sources, the Inventaire
  deviations, room States, Declarations, past Conseils, the 7-day light
  summary and the earlier exchanges of the thread.

The LLM calls (vision observations, writing the Avis) come in PR 3. The photo
is never kept: nothing here, nor the table, can hold an image.
"""

import re
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from agentjardinier.advice import plant_entry, plant_factors
from agentjardinier.calendar import Calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.facteurs import lumiere_resume, meteo_marqueur
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.species import FicheEspece
from agentjardinier.thresholds import Thresholds

MAX_ECHANGES_PAR_FIL = 5
PLAFOND_QUOTIDIEN = 10
FENETRE_PLAFOND = timedelta(hours=24)
JOURS_DECLARATIONS = 30
CONSEILS_PASSES = 3
MAX_CONSEIL_CARACTERES = 600

STATUT_AVIS = "avis"
STATUT_ORIENTE = "oriente"
CANAL_UI = "ui"

CERTITUDES = ("net", "probable", "incertain")

MESSAGE_ORIENTATION = (
    "Ta question touche à une ingestion, à une toxicité, à un animal ou à un enfant :"
    " je ne donne pas d'avis sur ce point. Contacte sans attendre le centre antipoison"
    " de ta région ; en cas de malaise ou d'urgence, appelle le 15. Si c'est un animal,"
    " appelle ton vétérinaire. Garde la plante ou un morceau sous la main pour"
    " l'identifier."
)
MESSAGE_PLAFOND = (
    f"Plafond atteint : {PLAFOND_QUOTIDIEN} Avis sur les dernières 24 heures."
    " Reviens plus tard."
)

# Stems matched on accent-free lowercase text. Over-triggering is the safe
# direction: a false alarm costs one fixed message, a miss costs S2.
_CAS_GRAVE = re.compile(
    r"\b("
    r"mange\w*|avale\w*|ingere\w*|ingestion|machouill\w*|mache|machee?s?|"
    r"mord\w*|lech\w*|vomi\w*|"
    r"toxi\w*|empoison\w*|intoxi\w*|poison\w*|"
    r"chats?|chatons?|chiens?|chiots?|animal|animaux|lapins?|rongeurs?|"
    r"perroquets?|oiseaux?|cochons? d'inde|hamsters?|"
    r"bebes?|enfants?|gamins?|nourrissons?|tout-petits?"
    r")\b"
)


class AvisError(Exception):
    """Base class for Avis refusals the endpoint maps to an HTTP status."""


class AvisPlanteInconnue(AvisError):
    """The plant is not in the Inventaire: no Avis on an untracked plant."""


class AvisFilComplet(AvisError):
    """The thread already holds its 5 exchanges: Arnaud opens a new one."""


class AvisFilAutrePlante(AvisError):
    """The thread belongs to another plant: a thread never changes plant."""


class AvisPlafondAtteint(AvisError):
    """The 24 h ceiling is reached: no model is called."""


def _sans_accents(texte: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texte.lower()) if not unicodedata.combining(c)
    ).replace("’", "'")


def est_cas_grave(question: str) -> bool:
    """True when the question touches ingestion, toxicity, an animal or a child."""
    return _CAS_GRAVE.search(_sans_accents(question)) is not None


def nouveau_fil() -> str:
    return uuid.uuid4().hex


def plafond_atteint(store: SqliteSnapshotStore, now: datetime) -> bool:
    """True when the model-served Avis of the last 24 h reach the ceiling.

    Only ``avis`` count: an ``oriente`` exchange called no model.
    """
    cutoff = (now - FENETRE_PLAFOND).astimezone(UTC).isoformat()
    return store.count_avis_since(cutoff, STATUT_AVIS) >= PLAFOND_QUOTIDIEN


def verifier_fil(echanges: list[dict[str, Any]], plante: str) -> None:
    """Raise when the thread is full or belongs to another plant."""
    if any(echange["plante"] != plante for echange in echanges):
        raise AvisFilAutrePlante("un fil de discussion ne change pas de plante")
    if len(echanges) >= MAX_ECHANGES_PAR_FIL:
        raise AvisFilComplet(
            f"ce fil a atteint ses {MAX_ECHANGES_PAR_FIL} échanges : ouvre un nouveau fil"
        )


def _bloc_fiche(plant: Plant, fiche: FicheEspece | None) -> list[str]:
    """What the Fiche espèce says, with its sources: the cited block of the Avis."""
    if fiche is None or plant.a_documenter:
        return [
            "Fiche espèce : AUCUNE (espèce non documentée, Ébauche). Aucune"
            " prescription d'entretien propre à l'espèce ; le bloc « Ce que dit la"
            " fiche » dit que la fiche est en cours de recherche."
        ]
    lines = [
        f"Fiche espèce « {fiche.espece} » (révision du {fiche.revise_le}, auteur"
        f" {fiche.auteur}) :",
        f"- Lumière : {fiche.lumiere}",
        f"- Arrosage : {fiche.arrosage}",
        f"- Saisonnalité : {fiche.saisonnalite}",
    ]
    if fiche.note:
        lines.append(f"- Note : {fiche.note}")
    lines.append("Sources de la fiche :")
    for source in fiche.sources:
        extrait = f" — « {source.extrait} »" if source.extrait else ""
        lines.append(f"- {source.url}{extrait}")
    return lines


def _declarations_recentes(
    store: SqliteSnapshotStore, plant: Plant, now: datetime
) -> list[str]:
    cutoff = (now - timedelta(days=JOURS_DECLARATIONS)).date().isoformat()
    rows = [
        row
        for row in store.recent_declarations(plant.nom, limit=100)
        if row["date_declaree"] >= cutoff
    ]
    if not rows:
        return [f"Déclarations des {JOURS_DECLARATIONS} derniers jours : aucune."]
    lines = [f"Déclarations des {JOURS_DECLARATIONS} derniers jours :"]
    for row in sorted(rows, key=lambda r: r["date_declaree"]):
        note = f", note : {row['note']}" if row["note"] else ""
        lines.append(f"- {row['date_declaree']} : {row['type']}{note}")
    return lines


def _conseils_passes(store: SqliteSnapshotStore, plant: Plant) -> list[str]:
    rows = store.recent_advice(plant.nom, limit=CONSEILS_PASSES)
    if not rows:
        return ["Conseils passés de la plante : aucun."]
    lines = ["Conseils passés de la plante (du plus récent au plus ancien) :"]
    for row in rows:
        texte = " ".join(row["texte"].split())
        if len(texte) > MAX_CONSEIL_CARACTERES:
            texte = texte[:MAX_CONSEIL_CARACTERES].rstrip() + "…"
        lines.append(f"- {row['horodatage'][:10]} : {texte}")
    return lines


def _echanges_du_fil(echanges: list[dict[str, Any]]) -> list[str]:
    if not echanges:
        return []
    lines = ["Échanges précédents de ce fil (du plus ancien au plus récent) :"]
    for echange in echanges:
        lines.append(f"- Question : {' '.join(echange['question'].split())}")
        lines.append(f"  Avis : {' '.join(echange['texte'].split())}")
        if echange["observations"]:
            vues = "; ".join(obs["signe"] for obs in echange["observations"])
            lines.append(f"  Observations lues sur la photo à cet échange : {vues}")
    return lines


def contexte_avis(
    plant: Plant,
    inventory: Inventory,
    store: SqliteSnapshotStore,
    thresholds: Thresholds,
    calendar: Calendar,
    now: datetime,
    echanges: list[dict[str, Any]] | None = None,
) -> str:
    """Everything the Avis may read about one plant, nothing else.

    Same verified inputs as a Conseil (States, Declarations, calendar, light),
    plus the Fiche espèce with its sources, the Declarations of the last
    30 days, the past Conseils and the earlier exchanges of the thread.
    """
    latest = store.latest_per_entity()
    last_declarations = store.last_declaration_per_type(plant.nom)
    lumiere = lumiere_resume(
        store.light_readings_since(now - timedelta(days=7)),
        thresholds.lumiere.part_jour_eclairee_min,
    )
    _, factor_lines = plant_factors(
        plant,
        inventory,
        latest,
        thresholds,
        calendar,
        last_declarations,
        lumiere,
        meteo_marqueur(latest, thresholds.meteo),
        now,
    )
    lines = [f"Aujourd'hui : {now.date().isoformat()}."]
    lines.append(
        plant_entry(plant, inventory, latest, thresholds, last_declarations, now, factor_lines)
    )
    lines.extend(_bloc_fiche(plant, inventory.fiche_of(plant.id)))
    lines.extend(_declarations_recentes(store, plant, now))
    lines.extend(_conseils_passes(store, plant))
    lines.extend(_echanges_du_fil(echanges or []))
    return "\n".join(lines)
