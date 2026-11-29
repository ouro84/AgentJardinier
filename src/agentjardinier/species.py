"""The agent's sourced memory: Fiche espèce (ADR 0008, issue #21).

A Fiche espèce is what the agent knows about a species, always sourced. This
module holds the pure part: the fiche contract (validation, no fiche without
an http(s) source), the seed loader, and the matching of a free species name
(a vision candidate, a typed name) to a fiche.

Matching never guesses (ADR 0008, "ne jamais inventer"):

- a species fiche matches its binomial or one of its synonyms (old
  binomials such as Sansevieria trifasciata), cultivar and hybrid marks
  ignored;
- a genus fiche (``rang: genre``, e.g. Goeppertia spp.) matches any species
  of its genus or of a genus synonym (Calathea);
- anything else - same genus but another species, a bare genus for a
  species fiche - has no fiche.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

GROUPES = ("A", "B", "C", "D", "E")
RANGS = ("espece", "genre")
SEUILS = ("air_sec", "air_humide", "froid", "chaud")
_TEXTES = ("espece", "groupe", "lumiere", "arrosage", "saisonnalite")


class SpeciesError(ValueError):
    """A fiche breaks the contract (missing field, no source, bad value)."""


@dataclass(frozen=True)
class FicheEspece:
    espece: str
    rang: str
    noms_communs: tuple[str, ...]
    synonymes: tuple[str, ...]
    groupe: str
    lumiere: str
    arrosage: str
    saisonnalite: str
    exigences: dict[str, float] = field(hash=False)
    sources: tuple[str, ...]
    auteur: str
    revise_le: str
    note: str | None = None

    @property
    def nom_courant(self) -> str:
        return self.noms_communs[0] if self.noms_communs else self.espece


def normaliser(nom: str) -> str:
    """Lowercase genus + epithet: accents, cultivars, hybrid and rank marks off."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFKD", nom) if not unicodedata.combining(c)
    )
    texte = re.sub(r"['\"‘’“”].*$", "", sans_accents)  # cultivar name onwards
    texte = texte.replace("×", " ").replace(" x ", " ")
    texte = re.sub(r"\(.*?\)", " ", texte)
    mots = [m for m in re.split(r"\s+", texte.strip().lower()) if m]
    mots = [m for m in mots if m not in ("spp.", "sp.", "spp", "sp", "hybrides", "hybride")]
    return " ".join(mots[:2])


def rattacher(nom: str, fiches: list[FicheEspece]) -> FicheEspece | None:
    """The fiche of a free species name, or None - never a guess."""
    binome = normaliser(nom)
    if binome == "":
        return None
    genre = binome.split()[0]
    if " " in binome:
        for fiche in fiches:
            if fiche.rang != "espece":
                continue
            noms = {normaliser(fiche.espece), *(normaliser(s) for s in fiche.synonymes)}
            if binome in noms:
                return fiche
    for fiche in fiches:
        if fiche.rang != "genre":
            continue
        genres = {normaliser(fiche.espece), *(normaliser(s) for s in fiche.synonymes)}
        if genre in genres and " " in binome:
            return fiche
    return None


def _texte(brut: dict[str, Any], cle: str, contexte: str) -> str:
    valeur = brut.get(cle)
    if not isinstance(valeur, str) or not valeur.strip():
        raise SpeciesError(f"{contexte}: {cle} must be a non-empty string")
    return valeur.strip()


def _liste(brut: dict[str, Any], cle: str, contexte: str) -> tuple[str, ...]:
    valeur = brut.get(cle, [])
    if not isinstance(valeur, list) or not all(isinstance(v, str) and v.strip() for v in valeur):
        raise SpeciesError(f"{contexte}: {cle} must be a list of non-empty strings")
    return tuple(v.strip() for v in valeur)


def fiche_depuis_dict(brut: Any, auteur: str, revise_le: str) -> FicheEspece:
    """Validate one raw fiche; SpeciesError on any breach of the contract."""
    if not isinstance(brut, dict):
        raise SpeciesError("fiche must be a mapping")
    contexte = f"fiche {brut.get('espece')!r}"
    textes = {cle: _texte(brut, cle, contexte) for cle in _TEXTES}
    rang = brut.get("rang")
    if rang not in RANGS:
        raise SpeciesError(f"{contexte}: rang must be one of {RANGS}")
    if textes["groupe"] not in GROUPES:
        raise SpeciesError(f"{contexte}: groupe must be one of {GROUPES}")
    sources = _liste(brut, "sources", contexte)
    if not sources or not all(s.startswith(("https://", "http://")) for s in sources):
        raise SpeciesError(f"{contexte}: sources must hold at least one http(s) URL")
    exigences_brutes = brut.get("exigences") or {}
    if not isinstance(exigences_brutes, dict) or not set(exigences_brutes) <= set(SEUILS):
        raise SpeciesError(f"{contexte}: exigences keys must be among {SEUILS}")
    exigences: dict[str, float] = {}
    for cle, valeur in exigences_brutes.items():
        if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
            raise SpeciesError(f"{contexte}: exigences.{cle} must be a number")
        exigences[cle] = float(valeur)
    note = brut.get("note")
    return FicheEspece(
        espece=textes["espece"],
        rang=rang,
        noms_communs=_liste(brut, "noms_communs", contexte),
        synonymes=_liste(brut, "synonymes", contexte),
        groupe=textes["groupe"],
        lumiere=textes["lumiere"],
        arrosage=textes["arrosage"],
        saisonnalite=textes["saisonnalite"],
        exigences=exigences,
        sources=sources,
        auteur=auteur,
        revise_le=revise_le,
        note=note.strip() if isinstance(note, str) and note.strip() else None,
    )


AUTEUR_AMORCE = "amorce"
DATE_AMORCE = "2026-11-18T00:00:00+00:00"  # fiches consulted on 17-18 Nov 2026


def charger_amorce(chemin: Path) -> list[FicheEspece]:
    """The versioned seed (migrations/seeds), validated fiche by fiche."""
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict) or not isinstance(brut.get("especes"), list):
        raise SpeciesError(f"{chemin.name}: top-level 'especes' list expected")
    fiches = [fiche_depuis_dict(e, AUTEUR_AMORCE, DATE_AMORCE) for e in brut["especes"]]
    especes = [normaliser(f.espece) for f in fiches]
    if len(set(especes)) != len(especes):
        raise SpeciesError(f"{chemin.name}: duplicate species in the seed")
    return fiches
