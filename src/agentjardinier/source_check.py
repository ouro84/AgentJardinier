"""The app opens every source Hermes cites (ADR 0009, issue #65).

A source is **verified** when its page answers and names the species (or a
synonym) or holds the cited extract; **refused** when the page does not
exist (404/410, unknown host) or exists without the name nor the extract -
the likely trace of a URL cited from a model's memory; **unverifiable**
when the site blocks robots, times out or serves something the app cannot
read (PDF, page rendered by script). The fiche contract then decides
(``agentjardinier.species``: at least two verified sources).
"""

import html
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx

from agentjardinier.species import SpeciesError, normaliser

TIMEOUT_SECONDS = 15.0
# A generic browser identity: many horticultural sites refuse unknown agents.
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
_MIN_TEXT_CHARS = 200  # below that, the page is a script shell, not an article
_INTROUVABLE = (404, 410)


@dataclass(frozen=True)
class Verdict:
    statut: str  # "verifiee" | "non_verifiable" | "refusee"
    raison: str


def _plat(texte: str) -> str:
    """Casefolded, accent-free, single-spaced text for matching."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sans_accents).strip().casefold()


def _texte_de_page(corps: str) -> str:
    sans_scripts = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", corps)
    sans_balises = re.sub(r"(?s)<[^>]+>", " ", sans_scripts)
    return _plat(html.unescape(sans_balises))


def verifier_source(
    client: httpx.Client, url: str, noms: tuple[str, ...], extrait: str | None
) -> Verdict:
    """Open one cited page and judge it; never raises on network errors."""
    try:
        reponse = client.get(
            url,
            follow_redirects=True,
            timeout=TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "fr,en;q=0.8"},
        )
    except httpx.TimeoutException:
        return Verdict("non_verifiable", "délai dépassé")
    except (httpx.ConnectError, httpx.UnsupportedProtocol, httpx.InvalidURL) as erreur:
        return Verdict("refusee", f"site injoignable ({type(erreur).__name__})")
    except httpx.HTTPError as erreur:
        return Verdict("non_verifiable", f"erreur réseau ({type(erreur).__name__})")
    if reponse.status_code in _INTROUVABLE:
        return Verdict("refusee", f"page introuvable (HTTP {reponse.status_code})")
    if not reponse.is_success:
        return Verdict("non_verifiable", f"accès refusé aux robots (HTTP {reponse.status_code})")
    type_contenu = reponse.headers.get("content-type", "")
    if "html" not in type_contenu and "text" not in type_contenu:
        return Verdict("non_verifiable", f"contenu non lisible ({type_contenu or 'inconnu'})")
    texte = _texte_de_page(reponse.text)
    if len(texte) < _MIN_TEXT_CHARS:
        return Verdict("non_verifiable", "page vide sans exécution de script")
    if any(normaliser(nom) and normaliser(nom) in texte for nom in noms):
        return Verdict("verifiee", "nom latin trouvé")
    if extrait and _plat(extrait) in texte:
        return Verdict("verifiee", "extrait trouvé")
    return Verdict("refusee", "page lue sans le nom latin ni l'extrait cité")


def verifier_fiche(client: httpx.Client, brut: dict[str, Any]) -> dict[str, Any]:
    """The raw fiche with each source's verification set by the app (any
    status Hermes sent is ignored). SpeciesError, before any network call,
    when a source is not a citation; SpeciesError listing every refused
    source after the checks."""
    sources = brut.get("sources")
    if not isinstance(sources, list) or not sources:
        raise SpeciesError("sources must hold at least one cited source")
    for source in sources:
        if not isinstance(source, dict) or not str(source.get("extrait") or "").strip():
            raise SpeciesError("each source needs a url and an extrait")
    synonymes = brut.get("synonymes") or []
    noms = tuple(
        n for n in (brut.get("espece"), *synonymes) if isinstance(n, str) and n.strip()
    )
    verifiees: list[dict[str, Any]] = []
    refus: list[str] = []
    for source in sources:
        verdict = verifier_source(client, str(source.get("url", "")), noms, source.get("extrait"))
        if verdict.statut == "refusee":
            refus.append(f"{source.get('url')} : {verdict.raison}")
        verifiees.append({**source, "verification": verdict.statut})
    if refus:
        raise SpeciesError("sources refusées par la vérification : " + " ; ".join(refus))
    return {**brut, "sources": verifiees}
