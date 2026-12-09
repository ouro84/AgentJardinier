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
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

GROUPES = ("A", "B", "C", "D", "E")
RANGS = ("espece", "genre")
SEUILS = ("air_sec", "air_humide", "froid", "chaud")
_TEXTES = ("espece", "groupe", "lumiere", "arrosage", "saisonnalite")
ACTIONS_CALENDRIER = ("rempotage", "taille", "bouturage", "engrais")
VERIFICATIONS = ("verifiee", "non_verifiable")
MIN_DOMAINES_HERMES = 2
MIN_VERIFIEES_HERMES = 2
# Readable in the app (feedback of 2026-11-30): short French texts, the
# evidence lives in each source's extrait, never quoted in the texts.
MAX_TEXTE_HERMES = 300
MAX_NOTE_HERMES = 400
_GUILLEMETS = ('«', '»', '"', '“', '”')


class SpeciesError(ValueError):
    """A fiche breaks the contract (missing field, no source, bad value)."""


@dataclass(frozen=True)
class SourceCitee:
    """One cited source. The seed carries bare URLs; a Hermes revision
    carries the verbatim extract, the consultation date and the status the
    app set after opening the page (ADR 0009)."""

    url: str
    extrait: str | None = None
    consulte_le: str | None = None
    verification: str | None = None


@dataclass(frozen=True)
class Guidance:
    """A species-specific seasonal nudge: months 1-12 and a ready text."""

    fenetre: tuple[int, ...]
    texte: str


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
    sources: tuple[SourceCitee, ...]
    auteur: str
    revise_le: str
    note: str | None = None
    # Outdoor species only (ADR 0014): hardiness and what to do in winter.
    hivernage: str | None = None
    fenetres: dict[str, tuple[int, ...]] = field(default_factory=dict, hash=False)
    guidance: Guidance | None = None
    revision_id: int | None = None  # set by the store, never serialised

    @property
    def nom_courant(self) -> str:
        return self.noms_communs[0] if self.noms_communs else self.espece

    @property
    def urls(self) -> tuple[str, ...]:
        return tuple(source.url for source in self.sources)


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


def domaine(url: str) -> str:
    """The host of a source URL, ``www.`` off: two pages of one site count once."""
    hote = (urlsplit(url).hostname or "").lower()
    return hote.removeprefix("www.")


def _source(brut: Any, contexte: str) -> SourceCitee:
    if isinstance(brut, str):
        return SourceCitee(url=brut.strip())
    if not isinstance(brut, dict):
        raise SpeciesError(f"{contexte}: each source must be a URL or a mapping")
    champs: dict[str, str | None] = {}
    for cle in ("url", "extrait", "consulte_le", "verification"):
        valeur = brut.get(cle)
        if valeur is not None and not isinstance(valeur, str):
            raise SpeciesError(f"{contexte}: sources.{cle} must be a string")
        champs[cle] = valeur.strip() if isinstance(valeur, str) and valeur.strip() else None
    if champs["url"] is None:
        raise SpeciesError(f"{contexte}: each source needs a url")
    if champs["verification"] is not None and champs["verification"] not in VERIFICATIONS:
        raise SpeciesError(f"{contexte}: sources.verification must be one of {VERIFICATIONS}")
    return SourceCitee(
        url=champs["url"],
        extrait=champs["extrait"],
        consulte_le=champs["consulte_le"],
        verification=champs["verification"],
    )


def _sources(brut: dict[str, Any], auteur: str, contexte: str) -> tuple[SourceCitee, ...]:
    valeur = brut.get("sources", [])
    if not isinstance(valeur, list):
        raise SpeciesError(f"{contexte}: sources must be a list")
    sources = tuple(_source(v, contexte) for v in valeur)
    if not sources or not all(s.url.startswith(("https://", "http://")) for s in sources):
        raise SpeciesError(f"{contexte}: sources must hold at least one http(s) URL")
    if auteur != AUTEUR_HERMES:
        return sources
    # ADR 0009: a Hermes revision proves it opened its pages.
    for source in sources:
        if source.extrait is None or source.consulte_le is None:
            raise SpeciesError(f"{contexte}: each source needs an extrait and a consulte_le date")
        if source.verification is None:
            raise SpeciesError(f"{contexte}: each source needs its verification status")
    if len({domaine(s.url) for s in sources}) < MIN_DOMAINES_HERMES:
        raise SpeciesError(f"{contexte}: sources must span {MIN_DOMAINES_HERMES} distinct domains")
    verifiees = sum(1 for s in sources if s.verification == "verifiee")
    if verifiees < MIN_VERIFIEES_HERMES:
        raise SpeciesError(
            f"{contexte}: at least {MIN_VERIFIEES_HERMES} sources must be verified by the app"
        )
    return sources


def _textes_lisibles(textes: dict[str, str | None], contexte: str) -> None:
    """ADR 0009 + feedback 2026-11-30: a Hermes fiche reads like the app."""
    for cle, texte in textes.items():
        if texte is None:
            continue
        limite = MAX_NOTE_HERMES if cle == "note" else MAX_TEXTE_HERMES  # hivernage: 300
        if len(texte) > limite:
            raise SpeciesError(
                f"{contexte}: {cle} must stay under {limite} characters"
                " (short French text, evidence goes in sources[].extrait)"
            )
        if any(g in texte for g in _GUILLEMETS):
            raise SpeciesError(
                f"{contexte}: {cle} must quote nothing - the quotation belongs"
                " in sources[].extrait, the text is your own French wording"
            )


def _mois(valeur: Any) -> tuple[int, ...] | None:
    if not isinstance(valeur, list) or not valeur:
        return None
    if not all(isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 12 for m in valeur):
        return None
    if len(set(valeur)) != len(valeur):
        return None
    return tuple(valeur)


def _fenetres(brut: dict[str, Any], contexte: str) -> dict[str, tuple[int, ...]]:
    valeur = brut.get("fenetres") or {}
    if not isinstance(valeur, dict) or not set(valeur) <= set(ACTIONS_CALENDRIER):
        raise SpeciesError(f"{contexte}: fenetres keys must be among {ACTIONS_CALENDRIER}")
    fenetres: dict[str, tuple[int, ...]] = {}
    for action, mois in valeur.items():
        lus = _mois(mois)
        if lus is None:
            raise SpeciesError(f"{contexte}: fenetres.{action} must list distinct months 1-12")
        fenetres[action] = lus
    return fenetres


def _guidance(brut: dict[str, Any], contexte: str) -> Guidance | None:
    valeur = brut.get("guidance")
    if valeur is None:
        return None
    if not isinstance(valeur, dict):
        raise SpeciesError(f"{contexte}: guidance must be a mapping")
    mois = _mois(valeur.get("fenetre"))
    texte = valeur.get("texte")
    if mois is None or not isinstance(texte, str) or not texte.strip():
        raise SpeciesError(f"{contexte}: guidance needs distinct months 1-12 and a texte")
    return Guidance(fenetre=mois, texte=texte.strip())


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
    sources = _sources(brut, auteur, contexte)
    exigences_brutes = brut.get("exigences") or {}
    if not isinstance(exigences_brutes, dict) or not set(exigences_brutes) <= set(SEUILS):
        raise SpeciesError(f"{contexte}: exigences keys must be among {SEUILS}")
    exigences: dict[str, float] = {}
    for cle, valeur in exigences_brutes.items():
        if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
            raise SpeciesError(f"{contexte}: exigences.{cle} must be a number")
        exigences[cle] = float(valeur)
    note = brut.get("note")
    hivernage_brut = brut.get("hivernage")
    if hivernage_brut is not None and not isinstance(hivernage_brut, str):
        raise SpeciesError(f"{contexte}: hivernage must be a text")
    hivernage = hivernage_brut.strip() if isinstance(hivernage_brut, str) and hivernage_brut.strip() else None
    if auteur == AUTEUR_HERMES:
        _textes_lisibles(
            {
                "lumiere": textes["lumiere"],
                "arrosage": textes["arrosage"],
                "saisonnalite": textes["saisonnalite"],
                "note": note.strip() if isinstance(note, str) else None,
                "hivernage": hivernage,
            },
            contexte,
        )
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
        hivernage=hivernage,
        fenetres=_fenetres(brut, contexte),
        guidance=_guidance(brut, contexte),
    )


def contenu_de(fiche: FicheEspece) -> dict[str, Any]:
    """The stored JSON of a revision: author, date and id live in columns."""
    contenu = asdict(fiche)
    for cle in ("auteur", "revise_le", "revision_id"):
        contenu.pop(cle)
    return contenu


AUTEUR_AMORCE = "amorce"
AUTEUR_HERMES = "hermes"
AUTEUR_ARNAUD = "arnaud"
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
