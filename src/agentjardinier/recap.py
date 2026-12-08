"""Weekly recap: one actionable message, computed agent-side (#25).

Locked verdict (grilling 2026-11-19, traced on the issue):

- Sections in the locked order: entretiens dus (retards + missing
  declarations), plantes hors zone, guidance (open windows for the current
  inventory), la semaine (factual counts), conseil de la semaine, action
  de la semaine - the deterministic closing line: retard > demande >
  hors zone > guidance > conseil target. A recap without an action is a
  defect (S3).
- The conseil de la semaine is a REAL ``get_advice`` call (once a week)
  for THE most concerning plant (most overdue retard > out-of-zone >
  first in inventory), relayed as is: that is the S3 "true actionable
  conseil". Cascade exhausted or no snapshot => the recap still goes out,
  without the conseil, the degradation is traced in the payload (that
  week does not count for S3).
- Templates in ``ecrire-comme-arnaud`` style: sections in plain text
  ending with ":", short concrete lines, "=>" consequences, no dosage,
  no chemistry (S2). Reuses the alert/guidance builders: one wording
  source per family.
- The recap is journaled (``sollicitations_log``, type ``recap``): M5
  material. No silence window (fixed weekly rhythm).
- The week counts are taken BEFORE the recap's own conseil call: the
  numbers describe the week that was, not the message being built.
"""

from datetime import datetime, timedelta
from typing import Any

from agentjardinier import llm
from agentjardinier.advice import AdviceNoSnapshots, generate_advice
from agentjardinier.alerts import (
    etat_sollicitations,
    guidance_sollicitations,
    retard_texte,
)
from agentjardinier.calendar import Calendar
from agentjardinier.care import ARROSAGE, due_care
from agentjardinier.inventory import Inventory, Plant
from agentjardinier.evaluation import evaluation_payload
from agentjardinier.journal import avec_reference, is_actionable, reference
from agentjardinier.rooms import latest_with_estimates
from agentjardinier.outdoor import pluie_repousse_arrosage
from agentjardinier.thresholds import Thresholds


def _french_date(now: datetime) -> str:
    return now.strftime("%d/%m/%Y")


def _demande_line(nom: str) -> str:
    return f'- {nom} : dernier arrosage inconnu => dis-le-moi ("j\'ai arrosé {nom}").'


def _collect_dues(
    inventory: Inventory,
    calendar: Calendar,
    store: Any,
    now: datetime,
    thresholds: Thresholds,
    latest: dict[str, tuple[str, str, dict[str, Any]]],
) -> tuple[list, list[str]]:
    """(retards, demandes) over the whole inventory, inventory order.

    Rain postpones an outdoor plant's watering retard (ADR 0014).
    """
    retards: list = []
    demandes: list[str] = []
    for plant in inventory.plants:
        pluie = pluie_repousse_arrosage(plant, latest, thresholds, now) is not None
        due = due_care(
            plant, store.last_declaration_per_type(plant.nom), calendar, now, pluie
        )
        retards.extend(due.retards)
        demandes.extend(due.demandes_arrosage)
    return retards, demandes


def _conseil_target(
    inventory: Inventory, retards: list, etats: list
) -> Plant:
    """Most concerning plant: most overdue retard > out-of-zone > first."""
    if retards:
        worst = max(retards, key=lambda retard: retard.jours - retard.frequence_jours)
        return worst.plant
    if etats:
        return inventory.by_nom[etats[0].plante.casefold()]
    return inventory.plants[0]


def _action_line(
    inventory: Inventory,
    retards: list,
    demandes: list[str],
    etats: list,
    guidance: list,
    conseil_cible: Plant | None,
) -> str:
    if retards:
        worst = max(retards, key=lambda retard: retard.jours - retard.frequence_jours)
        if worst.type_ == ARROSAGE:
            retard_jours = worst.jours - worst.frequence_jours
            return (
                f"Action de la semaine : {worst.plant.nom}, arrosage en retard"
                f" de {retard_jours} jour(s) => arrose à fond puis vide la"
                " soucoupe."
            )
        return (
            f"Action de la semaine : {worst.plant.nom}, engrais en retard =>"
            " apport dilué au prochain arrosage."
        )
    if demandes:
        return (
            f"Action de la semaine : dis-moi ton dernier arrosage"
            f" ({demandes[0]}), je le note."
        )
    if etats:
        first = etats[0]
        # The alert line IS the action: keep its concrete consequence part.
        consigne = first.texte.split(" => ", 1)[1]
        return f"Action de la semaine : {first.plante} - {consigne}"
    if guidance:
        return f"Action de la semaine : {guidance[0].texte}"
    if conseil_cible is not None:
        return (
            f"Action de la semaine : l'action du Conseil de"
            f" {conseil_cible.nom} ci-dessus."
        )
    return (
        f"Action de la semaine : dis-moi ton dernier arrosage de"
        f" {inventory.plants[0].nom}, je le note."
    )


def _rappel_notation(store: Any, settings: Any, now: datetime) -> str | None:
    """The "à noter" line while the period runs under 80 % coverage (ADR 0010).

    Computed before the recap journals itself: this recap is not counted.
    """
    evaluation = evaluation_payload(store, getattr(settings, "evaluation_start", None), now)
    if evaluation["statut"] not in ("en_cours", "rattrapage"):
        return None
    s1 = evaluation["s1"]
    if s1["couverture"] is None or s1["valide"]:
        return None
    return (
        f"À noter : {s1['a_noter']} message(s) attendent ta note"
        f" (couverture {round(s1['couverture'] * 100)} %,"
        f" il en faut {round(s1['couverture_min'] * 100)} %)"
        " => réponds-y sur Telegram ou passe par le Journal."
    )


def recap_payload(
    inventory: Inventory,
    thresholds: Thresholds,
    calendar: Calendar,
    store: Any,
    now: datetime,
    settings: Any,
    transport: Any | None = None,
) -> dict[str, Any]:
    """The weekly message: sections, one conseil, one closing action."""
    latest = latest_with_estimates(store.latest_per_entity())
    etats = etat_sollicitations(inventory, thresholds, latest)
    guidance = guidance_sollicitations(inventory, calendar, now)
    retards, demandes = _collect_dues(inventory, calendar, store, now, thresholds, latest)

    cutoff = (now - timedelta(days=7)).isoformat()
    declarations_semaine = store.count_declarations_since(cutoff)
    conseils_semaine = store.count_advice_since(cutoff)

    conseil_texte: str | None = None
    conseil_erreur: str | None = None
    cible: Plant | None = None
    if latest:
        cible = _conseil_target(inventory, retards, etats)
        try:
            result = generate_advice(
                settings=settings,
                inventory=inventory,
                store=store,
                thresholds=thresholds,
                calendar=calendar,
                plant_id=cible.id,
                transport=transport,
                now=now,
                origine="recap",
            )
            conseil_texte = result["conseil"]
        except (AdviceNoSnapshots, llm.LlmError) as exc:
            conseil_erreur = str(exc)

    lines: list[str] = [f"Récap hebdo des plantes du {_french_date(now)} :"]

    if retards or demandes:
        lines.append("Entretiens dus :")
        for retard in retards:
            lines.append(f"- {retard_texte(retard)}")
        for nom in demandes:
            lines.append(_demande_line(nom))
    if etats:
        lines.append("Plantes hors zone :")
        for etat in etats:
            lines.append(f"- {etat.texte}")
    if guidance:
        lines.append("Guidance :")
        for nudge in guidance:
            lines.append(f"- {nudge.texte}")

    lines.append(
        f"La semaine : {declarations_semaine} Déclaration(s) reçue(s),"
        f" {conseils_semaine} Conseil(s) servi(s)."
    )
    a_noter = _rappel_notation(store, settings, now)
    if a_noter is not None:
        lines.append(a_noter)

    if conseil_texte is not None:
        lines.append("Conseil de la semaine :")
        lines.append(conseil_texte)
    elif conseil_erreur is not None:
        lines.append(
            "Conseil de la semaine : indisponible (cascade LLM épuisée) -"
            " redemande-le-moi plus tard."
        )

    lines.append(_action_line(inventory, retards, demandes, etats, guidance, cible))
    texte = "\n".join(lines)

    recap_id = store.create_sollicitation(
        type_="recap",
        plante=None,
        cle=f"recap:{now.date().isoformat()}",
        texte=texte,
        envoyee_le=now.isoformat(),
        actionnable=is_actionable("recap", conseil_inclus=conseil_texte is not None),
    )
    return {
        "texte": avec_reference(texte, "sollicitation", recap_id),
        "ref": reference("sollicitation", recap_id),
        "genere_le": now.isoformat(),
        "conseil_inclus": conseil_texte is not None,
        "conseil_erreur": conseil_erreur,
        "note": "relaye le texte du récap tel quel : c'est le récap hebdomadaire",
    }
