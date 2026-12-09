"""Hermes enriches the agent's sourced memory (ADR 0009, issue #65).

Pure part of the MCP tools: which species wait for a fiche (the gaps),
which names Arnaud must clarify first, which refused revisions Hermes may
take up once more, and the writing method served with them.

Relance rule (grilling #65, Q3c): a refused Hermes revision is served once
more with its motif; after a second refusal the species waits for Arnaud's
request (``sur_demande``). Refusals count only after the current fiche, so
an accepted revision resets the count.
"""

import re
from pathlib import Path
from typing import Any

from agentjardinier.db import Refus
from agentjardinier.inventory import Inventory
from agentjardinier.species import AUTEUR_HERMES, FicheEspece, normaliser

_REPO_ROOT = Path(__file__).resolve().parents[2]
METHODE_PATH = _REPO_ROOT / "docs" / "knowledge" / "methode-fiche.md"
MAX_REFUS_AVANT_DEMANDE = 2

# The shape write_species_fiche expects, each value saying what goes there.
SCHEMA_FICHE: dict[str, Any] = {
    "espece": "nom latin accepté (binôme), ou genre pour rang genre",
    "rang": "espece | genre",
    "noms_communs": ["nom français usuel, le plus courant en premier"],
    "synonymes": ["ancien binôme"],
    "groupe": "A | B | C | D | E",
    "lumiere": "français, 300 caractères max, sans citation ni guillemet",
    "arrosage": "français, 300 caractères max, signal d'abord, sans citation",
    "saisonnalite": "français, 300 caractères max (rempotage, bouturage, taille, engrais)",
    "exigences": {"froid": "°C, optionnel ; pour une espèce de plein air : le minimum supporté dehors, si une source le chiffre", "chaud": "°C, optionnel",
                  "air_sec": "% HR, optionnel", "air_humide": "% HR, optionnel"},
    "sources": [
        {
            "url": "https://… (page ouverte)",
            "extrait": "une ou deux phrases copiées mot pour mot de la page",
            "consulte_le": "AAAA-MM-JJ",
        }
    ],
    "fenetres": {"taille": ["mois 1-12, optionnel, seulement si une source contredit le défaut"]},
    "guidance": {"fenetre": ["mois 1-12"], "texte": "consigne ponctuelle sourcée, optionnelle"},
    "hivernage": "plantes de plein air : rusticité et conduite l'hiver (dehors, voile, à rentrer, annuelle ou vivace), 300 caractères max, sans citation ; optionnel pour une plante d'intérieur",
    "note": "français, 400 caractères max : toxicité, particularités (optionnel)",
}


def est_binome(nom: str) -> bool:
    """True for a Latin binomial (or a ``Genus spp.`` genus name): what
    Hermes can research without guessing the plant's identity."""
    brut = nom.strip()
    if not brut or any(c.isdigit() for c in brut):
        return False
    if any(ord(c) > 127 for c in brut.replace("×", "")):
        return False  # Latin names carry no accent: a French common name
    mots = normaliser(brut).split()
    if len(mots) == 1:
        return bool(re.search(r"\bspp?\.?\s*$", brut.lower()))
    if len(mots) != 2:
        return False
    genre, epithete = mots
    return bool(
        re.fullmatch(r"[a-z]+", genre)
        and re.fullmatch(r"[a-z]+(-[a-z]+)?", epithete)
        and len(epithete) >= 3
    )


def methode() -> str:
    return METHODE_PATH.read_text(encoding="utf-8")


def inventaire_recharge(inventory: Inventory, fiches: list[FicheEspece]) -> Inventory:
    """Same raw plants, fresh memory: an Ébauche is lifted (or back) at once."""
    return Inventory(inventory.raw_plants, fiches)


def _refus_hermes(refus: list[Refus], cle: str, apres: int) -> list[str]:
    return [
        r.motif
        for r in refus
        if normaliser(r.espece) == cle
        and r.auteur_revision == AUTEUR_HERMES
        and r.revision_id > apres
    ]


def lacunes(inventory: Inventory, refus: list[Refus]) -> dict[str, list[dict[str, Any]]]:
    """The species waiting for Hermes, grouped by what he must do."""
    ebauches: dict[str, tuple[str, list[str]]] = {}
    documentees: dict[str, tuple[FicheEspece, list[str]]] = {}
    for plant in inventory.plants:
        fiche = inventory.fiche_of(plant.id)
        if fiche is None:
            cle = normaliser(plant.espece) or plant.espece.casefold()
            ebauches.setdefault(cle, (plant.espece, []))[1].append(plant.nom)
        else:
            documentees.setdefault(normaliser(fiche.espece), (fiche, []))[1].append(plant.nom)

    resultat: dict[str, list[dict[str, Any]]] = {
        "a_documenter": [],
        "noms_a_preciser": [],
        "a_reprendre": [],
        "sur_demande": [],
    }
    for cle, (espece, plantes) in sorted(ebauches.items()):
        if not est_binome(espece):
            resultat["noms_a_preciser"].append({"espece": espece, "plantes": plantes})
            continue
        motifs = _refus_hermes(refus, cle, apres=0)
        groupe = "a_documenter" if len(motifs) < MAX_REFUS_AVANT_DEMANDE else "sur_demande"
        resultat[groupe].append({"espece": espece, "plantes": plantes, "motifs_refus": motifs})
    for cle, (fiche, plantes) in sorted(documentees.items()):
        motifs = _refus_hermes(refus, cle, apres=fiche.revision_id or 0)
        if not motifs:
            continue
        groupe = "a_reprendre" if len(motifs) < MAX_REFUS_AVANT_DEMANDE else "sur_demande"
        resultat[groupe].append({"espece": fiche.espece, "plantes": plantes, "motifs_refus": motifs})
    return resultat
