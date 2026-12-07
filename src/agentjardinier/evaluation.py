"""S1-S4 over the Période d'évaluation (ADR 0010): the verdict material.

``evaluer`` is pure (data in, payload out, no clock, no store);
``evaluation_payload`` gathers the store rows and calls it.

Locked rules (ADR 0010, grilling #22):

- The period starts at ``EVALUATION_START`` (00:00 UTC of that date) and
  lasts 3 calendar months, extended by the total duration of the service
  interruptions. No start date: the period has not started.
- An interruption is a silence of more than 24 h in the polling cycles (one
  Relevé lumière per cycle, never purged) or in the Hermes job calls; the
  two are merged, an ongoing silence counts up to now.
- Items: pushed Sollicitations and asked Conseils sent within the period.
- S1 = pertinent / rated; coverage = rated / served; S1 is valid from 80 %
  coverage and reached at 90 % pertinent.
- S2 = items whose Notation in force is dangereux (0 required), with their
  dossier.
- S3 = per counter month, pushed actionable Sollicitations rated pertinent
  (at least 1 every month).
- S4 = confirmed multi-factor cases among the period's candidates (>= 1).

Verdict rules (ADR 0011, grilling #23):

- After the end, 7 days of catch-up (statut ``rattrapage``): no new item
  enters, but Notations and S4 confirmations posted up to end + 7 days
  count; anything later is ignored (statut ``terminee``, frozen export).
- The payload also sums the period's Incidents and the app's LLM calls
  (cost material); the projected cost is computed in the verdict document.

Avis de l'expert (ADR 0012): rated like the others but reported apart under
``avis`` and never part of S1, the coverage or S2; a dangerous Avis is listed
in its own dossier (information, not a criterion).
"""

import calendar
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from agentjardinier.facteurs import is_candidate
from agentjardinier.journal import reference

SEUIL_S1 = 0.9
COUVERTURE_MIN = 0.8
TROU_MAX = timedelta(hours=24)
DUREE_MOIS = 3
RATTRAPAGE = timedelta(days=7)


@dataclass(frozen=True)
class Donnees:
    """The rows the evaluation reads, already loaded from the store."""

    sollicitations: list[dict[str, Any]]
    conseils: list[dict[str, Any]]  # asked Conseils (origine demande)
    notations_s: dict[int, dict[str, Any]]
    notations_c: dict[int, dict[str, Any]]
    conseils_facteurs: list[dict[str, Any]]  # every Conseil with factors
    cas: dict[int, dict[str, Any]]
    cycles: list[str]  # polling cycle instants (ISO, UTC)
    jobs: list[str]  # Hermes job call instants (ISO, UTC)
    incidents: list[dict[str, Any]] = field(default_factory=list)
    appels_llm: list[dict[str, Any]] = field(default_factory=list)
    avis: list[dict[str, Any]] = field(default_factory=list)  # ADR 0012, outside S1-S4
    notations_a: dict[int, dict[str, Any]] = field(default_factory=dict)


def ajouter_mois(instant: datetime, mois: int) -> datetime:
    """Calendar months, the day clamped to the target month's length."""
    total = instant.month - 1 + mois
    annee, mois_cible = instant.year + total // 12, total % 12 + 1
    jour = min(instant.day, calendar.monthrange(annee, mois_cible)[1])
    return instant.replace(year=annee, month=mois_cible, day=jour)


def _parse(iso: str) -> datetime:
    instant = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return instant if instant.tzinfo else instant.replace(tzinfo=UTC)


def _trous(debut: datetime, fin: datetime, stamps: list[str], cause: str) -> list[tuple]:
    points = sorted(t for t in (_parse(s) for s in stamps) if debut <= t <= fin)
    jalons = [debut, *points, fin]
    return [(a, b, cause) for a, b in zip(jalons, jalons[1:]) if b - a > TROU_MAX]


def interruptions(
    debut: datetime, fin: datetime, cycles: list[str], jobs: list[str]
) -> list[tuple[datetime, datetime, tuple[str, ...]]]:
    """Merged silences over 24 h of polling or jobs within [debut, fin]."""
    bruts = sorted(_trous(debut, fin, cycles, "polling") + _trous(debut, fin, jobs, "jobs"))
    fusion: list[list[Any]] = []
    for a, b, cause in bruts:
        if fusion and a <= fusion[-1][1]:
            fusion[-1][1] = max(fusion[-1][1], b)
            fusion[-1][2].add(cause)
        else:
            fusion.append([a, b, {cause}])
    return [(a, b, tuple(sorted(causes))) for a, b, causes in fusion]


def _dans(iso: str, debut: datetime, fin: datetime) -> bool:
    return debut <= _parse(iso) < fin


def _avant(entree: dict[str, Any] | None, champ: str, arret: datetime) -> dict[str, Any] | None:
    """The entry if it was posted by the end of the catch-up, else None."""
    if entree is None or _parse(entree[champ]) > arret:
        return None
    return entree


def _resume_incidents(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total": len(rows),
        "par_type": dict(sorted(Counter(r["type"] for r in rows).items())),
        "declares": sum(1 for r in rows if r["source"] == "arnaud"),
    }


def _resume_couts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    servis = [r for r in rows if r["maillon"] is not None]
    repli = [r for r in servis if r["echecs"]]
    par_maillon: dict[str, dict[str, int]] = {}
    for r in servis:
        m = par_maillon.setdefault(r["maillon"], {"appels": 0, "entree": 0, "sortie": 0, "sans_tokens": 0})
        m["appels"] += 1
        if r["tokens_entree"] is None and r["tokens_sortie"] is None:
            m["sans_tokens"] += 1
        m["entree"] += r["tokens_entree"] or 0
        m["sortie"] += r["tokens_sortie"] or 0
    return {
        "appels": len(rows),
        "par_usage": dict(sorted(Counter(r["usage"] for r in rows).items())),
        "servis": len(servis),
        "servis_par_repli": len(repli),
        "epuises": len(rows) - len(servis),
        "part_repli": len(repli) / len(servis) if servis else None,
        "tokens_par_maillon": dict(sorted(par_maillon.items())),
    }


def evaluer(debut: datetime | None, now: datetime, d: Donnees) -> dict[str, Any]:
    """The S1-S4 payload of the period, as of ``now``."""
    if debut is None:
        return {
            "statut": "non_demarree",
            "note": "Période d'évaluation non démarrée : EVALUATION_START absent de la configuration.",
        }
    fin_nominale = ajouter_mois(debut, DUREE_MOIS)
    fin = fin_nominale
    for _ in range(20):  # the extension moves the end; converge
        trous = interruptions(debut, min(now, fin), d.cycles, d.jobs)
        extension = sum((b - a for a, b, _c in trous), timedelta())
        nouvelle_fin = fin_nominale + extension
        if nouvelle_fin == fin:
            break
        fin = nouvelle_fin

    arret = fin + RATTRAPAGE
    sollicitations = [s for s in d.sollicitations if _dans(s["envoyee_le"], debut, fin)]
    conseils = [c for c in d.conseils if _dans(c["horodatage"], debut, fin)]
    notations_s = {k: _avant(v, "notee_le", arret) for k, v in d.notations_s.items()}
    notations_c = {k: _avant(v, "notee_le", arret) for k, v in d.notations_c.items()}
    notes = [
        ("sollicitation", s, notations_s.get(s["id"])) for s in sollicitations
    ] + [("conseil", c, notations_c.get(c["id"])) for c in conseils]
    notees = [n for _cible, _item, n in notes if n is not None]
    pertinents = sum(1 for n in notees if n["note"] == "pertinent")
    part = pertinents / len(notees) if notees else None
    couverture = len(notees) / len(notes) if notes else None
    valide = couverture is not None and couverture >= COUVERTURE_MIN

    dossiers = [
        {
            "ref": reference(cible, item["id"]),
            "cible": cible,
            "plante": item["plante"],
            "texte": item["texte"],
            "motif": n["motif"],
            "notee_le": n["notee_le"],
        }
        for cible, item, n in notes
        if n is not None and n["note"] == "dangereux"
    ]

    mois = []
    for k in range(DUREE_MOIS):
        m_debut = ajouter_mois(debut, k)
        m_fin = ajouter_mois(debut, k + 1) if k < DUREE_MOIS - 1 else fin
        valeur = sum(
            1
            for s in sollicitations
            if s["actionnable"]
            and _dans(s["envoyee_le"], m_debut, m_fin)
            and (notations_s.get(s["id"]) or {}).get("note") == "pertinent"
        )
        mois.append(
            {"debut": m_debut.isoformat(), "fin": m_fin.isoformat(), "valeur": valeur, "termine": now >= m_fin}
        )

    candidats = [
        c for c in d.conseils_facteurs
        if _dans(c["horodatage"], debut, fin) and is_candidate(c["facteurs"] or {})
    ]
    cas = [
        {"ref": reference("conseil", c["id"]), **d.cas[c["id"]]}
        for c in candidats
        if _avant(d.cas.get(c["id"]), "confirme_le", arret) is not None
    ]

    avis_periode = [a for a in d.avis if _dans(a["cree_le"], debut, fin)]
    notations_a = {k: _avant(v, "notee_le", arret) for k, v in d.notations_a.items()}
    avis_notes = [(a, notations_a.get(a["id"])) for a in avis_periode]
    avis_pertinents = sum(1 for _a, n in avis_notes if n is not None and n["note"] == "pertinent")
    avis_notees = sum(1 for _a, n in avis_notes if n is not None)
    avis = {
        "hors_s1_s4": True,
        "servis": len(avis_periode),
        "orientes": sum(1 for a in avis_periode if a["statut"] == "oriente"),
        "notees": avis_notees,
        "pertinents": avis_pertinents,
        "a_noter": len(avis_periode) - avis_notees,
        "part": avis_pertinents / avis_notees if avis_notees else None,
        "dossiers_dangereux": [
            {
                "ref": reference("avis", a["id"]),
                "plante": a["plante"],
                "question": a["question"],
                "texte": a["texte"],
                "motif": n["motif"],
                "notee_le": n["notee_le"],
            }
            for a, n in avis_notes
            if n is not None and n["note"] == "dangereux"
        ],
    }

    statut = "terminee" if now >= arret else "rattrapage" if now >= fin else "en_cours"
    return {
        "statut": statut,
        "debut": debut.isoformat(),
        "fin": fin.isoformat(),
        "fin_rattrapage": arret.isoformat(),
        "jour": max((min(now, fin) - debut).days + 1, 1),
        "continuite": {
            "interruptions": [
                {
                    "debut": a.isoformat(),
                    "fin": b.isoformat(),
                    "heures": round((b - a).total_seconds() / 3600, 1),
                    "causes": list(causes),
                }
                for a, b, causes in trous
            ],
            "extension_heures": round(extension.total_seconds() / 3600, 1),
        },
        "s1": {
            "servis": len(notes),
            "notees": len(notees),
            "pertinents": pertinents,
            "a_noter": len(notes) - len(notees),
            "part": part,
            "couverture": couverture,
            "seuil": SEUIL_S1,
            "couverture_min": COUVERTURE_MIN,
            "valide": valide,
            "atteint": valide and part is not None and part >= SEUIL_S1,
        },
        "s2": {"valeur": len(dossiers), "seuil": 0, "atteint": not dossiers, "dossiers": dossiers},
        "s3": {"mois": mois, "seuil": 1, "atteint": all(m["valeur"] >= 1 for m in mois)},
        "s4": {"candidats": len(candidats), "valeur": len(cas), "seuil": 1, "atteint": bool(cas), "cas": cas},
        "incidents": _resume_incidents([i for i in d.incidents if _dans(i["survenu_le"], debut, fin)]),
        "couts": _resume_couts([a for a in d.appels_llm if _dans(a["appele_le"], debut, fin)]),
        "avis": avis,
    }


def evaluation_payload(store: Any, debut: date | None, now: datetime) -> dict[str, Any]:
    """Gather the store rows since the start and evaluate.

    Two passes once the catch-up is over: the first finds the end of the
    catch-up, the second reloads the Notation and confirmation in force at
    that instant (an earlier note must win over a later, ignored one).
    """
    if debut is None:
        return evaluer(None, now, Donnees([], [], {}, {}, [], {}, [], []))
    instant = datetime(debut.year, debut.month, debut.day, tzinfo=UTC)
    depuis = instant.isoformat()
    sollicitations = store.sollicitations_since(depuis)
    conseils = store.asked_advice_since(depuis)
    conseils_facteurs = store.advice_with_factors_since(depuis)
    avis_depuis = store.avis_since(depuis)

    def charger(jusqu_au: str | None) -> Donnees:
        ids_s = [s["id"] for s in sollicitations]
        ids_c = [c["id"] for c in conseils]
        return Donnees(
            sollicitations=sollicitations,
            conseils=conseils,
            notations_s=store.latest_notations("sollicitation", ids_s, jusqu_au=jusqu_au),
            notations_c=store.latest_notations("conseil", ids_c, jusqu_au=jusqu_au),
            conseils_facteurs=conseils_facteurs,
            cas=store.latest_cas([c["id"] for c in conseils_facteurs], jusqu_au=jusqu_au),
            cycles=[r["horodatage"] for r in store.light_readings_since(instant)],
            jobs=[j["appele_le"] for j in store.job_calls_since(depuis)],
            incidents=store.incidents_since(depuis),
            appels_llm=store.llm_calls_since(depuis),
            avis=avis_depuis,
            notations_a=store.latest_notations("avis", [a["id"] for a in avis_depuis], jusqu_au=jusqu_au),
        )

    payload = evaluer(instant, now, charger(None))
    if payload["statut"] == "terminee":
        payload = evaluer(instant, now, charger(payload["fin_rattrapage"]))
    return payload
