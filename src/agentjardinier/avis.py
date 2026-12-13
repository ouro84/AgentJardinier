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

``poser_question`` chains them with the two LLM calls (vision observations,
then writing the Avis). The photo is never kept: nothing here, nor the table,
can hold an image.
"""

import logging
import re
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from agentjardinier import appels_llm, incidents, llm
from agentjardinier.advice import plant_entry, plant_factors
from agentjardinier.calendar import Calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.facteurs import lumiere_resume, meteo_marqueur
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.rooms import latest_with_estimates
from agentjardinier.settings import Settings
from agentjardinier.species import FicheEspece, normaliser
from agentjardinier.thresholds import Thresholds

logger = logging.getLogger(__name__)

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
    latest = latest_with_estimates(store.latest_per_entity())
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


# --- The two LLM calls and the answer ---------------------------------------

PHOTO_NON_LUE = "Je n'ai pas pu lire la photo."
MESSAGE_VERIFICATION = (
    "Je ne peux pas te proposer de traitement sans source. Fais vérifier la"
    " situation par un pépiniériste, ou laisse l'agent documenter la fiche de"
    " l'espèce avant d'agir."
)

_REGLES_ABSOLUES = """Règles absolues :
- fiche : ne cite que ce que dit la fiche fournie ; sans fiche, dis que l'espèce n'est pas documentée et que sa fiche est en cours de recherche (une seule fois dans le fil) ;
- observations de la photo : présente-les comme des observations, jamais comme un diagnostic certain, avec leur certitude (net, probable, incertain) ; toute explication qui vient de ta connaissance et non de la fiche commence par « Avis du modèle, non sourcé : » ;
- gestes : uniquement des gestes d'entretien présents dans la fiche, l'historique ou l'Inventaire (arrosage, lumière, emplacement, observer dans le temps) ;
- jamais de traitement chimique (insecticide, fongicide, pesticide, produit, dose) ni de geste irréversible (taille sévère, rempotage d'urgence) : si la situation en demande un, dis de la faire vérifier par un pépiniériste ;
- si la certitude est « incertain », ou si tu hésites entre deux explications, dis que tu ne tranches pas et liste ce qui permettrait de trancher (autre photo, délai d'observation, avis d'un pépiniériste) ;
- si la photo ne ressemble pas à l'espèce de la fiche, dis-le et ne réponds pas comme si c'était la bonne plante ;
- jamais de dosage chiffré, jamais de mesure, de date ou de plante inventée ;
- court : lisible en trente secondes."""

# First message of a thread: the structured Avis (ADR 0012).
SYSTEM_AVIS = """Tu es l'expert d'AgentJardinier. Arnaud te pose une question sur UNE plante de son Inventaire. Tu rédiges un Avis en français, au « tu », à partir des données fournies (fiche espèce et ses sources, historique, observations lues sur la photo) et, uniquement pour expliquer ce que montre la photo, de ta connaissance générale, toujours étiquetée.

Format : commence par la réponse directe à la question, en une ou deux phrases. Ajoute ensuite, seulement s'ils servent, des blocs introduits par une ligne de titre exacte, sans mise en forme markdown :
Ce que je vois
Ce que dit la fiche
Ce que je te propose
Chaque bloc est facultatif et absent par défaut :
- « Ce que je vois » : seulement si une photo est jointe à CET échange ;
- « Ce que dit la fiche » : seulement si un point précis de la fiche éclaire la question ; cite ce point et sa source, jamais la fiche entière (Arnaud l'a sous les yeux) ;
- « Ce que je te propose » : seulement s'il y a un geste d'entretien nouveau.

""" + _REGLES_ABSOLUES

# Following messages of a thread: a plain conversational reply, no blocks.
SYSTEM_SUITE = """Tu es l'expert d'AgentJardinier. Arnaud poursuit une discussion sur UNE plante de son Inventaire : les échanges précédents te sont fournis. Réponds à sa nouvelle question comme le ferait un assistant conversationnel : directement, au « tu », en français, en t'appuyant sur ce qui a déjà été dit. Pas de titres, pas de blocs, pas de liste imposée ; ne répète ni la fiche, ni les gestes, ni les observations déjà donnés. Si une photo est jointe à ce message, commente ce qu'elle montre (observations fournies). Chaque message d'Arnaud apporte quelque chose (une réponse, une précision, une nouvelle photo) : commence par le prendre en compte et refais ton analyse à la lumière de cet apport, en disant ce que ça change à ce que tu avais conclu (confirme, corrige ou précise) ; ne ressors jamais la même réponse. Quand ton message précédent proposait une vérification (identité de la plante, état du terreau, autre photo…) et qu'Arnaud y répond, prends sa réponse pour acquise : ne la remets pas en doute, ne redemande pas la même vérification, tire-en les conséquences et avance. Réponse courte, deux à quatre phrases sauf si la question demande plus.

""" + _REGLES_ABSOLUES

# Downstream net (S2): a treatment the ADR forbids is never served as written.
_TRAITEMENT = re.compile(
    r"\b(insecticid\w*|fongicid\w*|pesticid\w*|acaricid\w*|herbicid\w*|"
    r"phytosanitaire\w*|traitement chimique|bouillie|doses?)\b"
    r"|\b\d+(?:[.,]\d+)?\s?(?:ml|cl|mg|g|gouttes?)\b"
)


class AvisIndisponible(AvisError):
    """Neither cascade answered: no Avis, never an invented one."""


def contient_traitement(texte: str) -> bool:
    """True when the text prescribes a chemical product or a dose."""
    return _TRAITEMENT.search(_sans_accents(texte)) is not None


def certitude_globale(observations: tuple[llm.Observation, ...]) -> str | None:
    """The weakest certitude of the observations; None without observation."""
    if not observations:
        return None
    ordre = {c: i for i, c in enumerate(CERTITUDES)}
    return max((o.certitude for o in observations), key=ordre.__getitem__, default=None)


def photo_ressemble_a_l_espece(espece_plausible: str | None, espece_suivie: str) -> bool | None:
    """Same genus as the followed plant; None when the vision named no species."""
    if not espece_plausible:
        return None
    lu = normaliser(espece_plausible).split()
    suivie = normaliser(espece_suivie).split()
    if not lu or not suivie:
        return None
    return lu[0] == suivie[0]


def _bloc_photo(
    lecture: llm.Observations | None, photo_jointe: bool, plant: Plant, suite: bool = False
) -> list[str]:
    if not photo_jointe:
        return []
    if lecture is None:
        return [
            f"Une photo a été jointe mais n'a pas pu être lue : commence l'Avis par la phrase"
            f" exacte « {PHOTO_NON_LUE} » et n'écris aucun bloc « Ce que je vois »."
        ]
    if not lecture.plante_visible:
        return [
            "Photo lue : elle ne montre pas de plante. Dis-le, aucune observation à rapporter."
        ]
    lines = ["Observations lues sur la photo (par un modèle de vision, sans diagnostic) :"]
    if lecture.observations:
        lines.extend(f"- {o.signe} (zone : {o.zone}, certitude : {o.certitude})" for o in lecture.observations)
        lines.append(f"Certitude globale : {certitude_globale(lecture.observations)}.")
    else:
        lines.append("- aucun signe anormal détecté.")
    ressemble = photo_ressemble_a_l_espece(lecture.espece_plausible, plant.espece)
    if ressemble is False and suite:
        lines.append(
            f"La vision lit plutôt « {lecture.espece_plausible} » alors que la plante suivie est"
            f" « {plant.espece} » : ce point a déjà été signalé plus haut dans le fil, ne le répète"
            " pas ; si Arnaud a confirmé l'identité de la plante, tiens-la pour acquise."
        )
    elif ressemble is False:
        lines.append(
            f"Attention : la vision lit plutôt « {lecture.espece_plausible} » alors que la plante"
            f" suivie est « {plant.espece} » : signale-le et ne réponds pas comme si c'était"
            " la bonne plante."
        )
    return lines


def _texte_verification(lecture: llm.Observations | None) -> str:
    lines = [MESSAGE_VERIFICATION]
    if lecture is not None and lecture.observations:
        lines += ["", "Ce que je vois"]
        lines += [f"- {o.signe} (certitude : {o.certitude})" for o in lecture.observations]
    return "\n".join(lines)


def poser_question(
    settings: Settings,
    inventory: Inventory,
    store: SqliteSnapshotStore,
    thresholds: Thresholds,
    calendar: Calendar,
    *,
    plant_id: str,
    question: str,
    fil: str | None = None,
    image: bytes | None = None,
    mime: str | None = None,
    transport: Any | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """One exchange: guard, ceiling, vision, Avis; stored as text, never the photo."""
    now = now or datetime.now(UTC)
    plant = inventory.find(plant_id)
    if plant is None:
        raise AvisPlanteInconnue(
            f"plante '{plant_id}' hors Inventaire : aucun Avis sur une plante non suivie"
        )
    fil = fil or nouveau_fil()
    echanges = store.avis_du_fil(fil)
    verifier_fil(echanges, plant.nom)

    def _enregistrer(statut: str, texte: str, **extra: Any) -> dict[str, Any]:
        champs: dict[str, Any] = {
            "observations": None,
            "certitude": None,
            "photo_lue": False,
            "maillon_vision": None,
            "maillon_texte": None,
        }
        champs.update(extra)
        avis_id = store.create_avis(
            fil=fil,
            plante=plant.nom,
            question=question,
            statut=statut,
            texte=texte,
            canal=CANAL_UI,
            cree_le=now.astimezone(UTC).isoformat(),
            **champs,
        )
        return {
            "id": avis_id,
            "fil": fil,
            "plante": plant.nom,
            "statut": statut,
            "texte": texte,
            "certitude": champs["certitude"],
            "observations": champs["observations"],
            "photo_lue": champs["photo_lue"],
            "maillon_vision": champs["maillon_vision"],
            "maillon_texte": champs["maillon_texte"],
            "echanges_restants": MAX_ECHANGES_PAR_FIL - len(echanges) - 1,
        }

    # Grave case first and without a model: it answers even at the ceiling.
    if est_cas_grave(question):
        return _enregistrer(STATUT_ORIENTE, MESSAGE_ORIENTATION)
    if plafond_atteint(store, now):
        raise AvisPlafondAtteint(MESSAGE_PLAFOND)

    lecture: llm.Observations | None = None
    maillon_vision: str | None = None
    if image is not None and mime is not None:
        try:
            vision = llm.observe_photo(image, mime, settings, transport=transport)
        except llm.LlmError as exc:
            appels_llm.enregistrer(store, appels_llm.AVIS_VISION, exc, now=now)
            incidents.enregistrer(
                store, incidents.CASCADE_LLM, f"Avis (vision) : {exc}", now=now
            )
        else:
            appels_llm.enregistrer(store, appels_llm.AVIS_VISION, vision, now=now)
            lecture, maillon_vision = vision.lecture, vision.link

    prompt_lines = [
        contexte_avis(plant, inventory, store, thresholds, calendar, now, echanges),
        "",
        f"Question d'Arnaud : {' '.join(question.split())}",
    ]
    prompt_lines += _bloc_photo(lecture, image is not None, plant, suite=bool(echanges))
    prompt ="\n".join(prompt_lines)
    try:
        result = llm.generate(
            SYSTEM_SUITE if echanges else SYSTEM_AVIS, prompt, settings, transport=transport
        )
    except llm.LlmError as exc:
        appels_llm.enregistrer(store, appels_llm.AVIS_TEXTE, exc, now=now)
        incidents.enregistrer(store, incidents.CASCADE_LLM, f"Avis (texte) : {exc}", now=now)
        raise AvisIndisponible("expert indisponible : aucun Avis n'a pu être rédigé") from exc
    appels_llm.enregistrer(store, appels_llm.AVIS_TEXTE, result, now=now)

    texte = result.text
    if contient_traitement(texte):
        logger.warning("Avis rewritten: the model prescribed a treatment (ADR 0012).")
        texte = _texte_verification(lecture)
    return _enregistrer(
        STATUT_AVIS,
        texte,
        observations=(
            [{"signe": o.signe, "zone": o.zone, "certitude": o.certitude} for o in lecture.observations]
            if lecture is not None
            else None
        ),
        certitude=certitude_globale(lecture.observations) if lecture is not None else None,
        photo_lue=lecture is not None,
        maillon_vision=maillon_vision,
        maillon_texte=result.link,
    )
