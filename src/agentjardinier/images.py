"""Reference photos for the species candidates of the add-by-photo flow
(issue #103, PR 2).

Two candidates with close Latin names cannot be told apart on text alone, so
each candidate carries one reference photo of its species. The backend only
*resolves a URL*: the browser loads the image from the source's CDN, nothing
is downloaded, stored or proxied here.

Sources, in order (free, no key): iNaturalist ``/v1/taxa`` (the species'
default photo), then Wikipedia's page summary (lead image). A photo is only
returned when the source's taxon is the *same name* - or a registered synonym
- as the candidate: a photo of the wrong plant is worse than none (same rule
as ``species.rattacher``: never a guess). Every failure (timeout, 5xx,
unknown name, no photo) is a plain ``None``: the candidate then shows
without an image and nothing blocks.

Hits are cached in memory by normalised binomial (a species' photo does not
change; the PoC runs one container, ADR 0003). Misses are not cached.

The manual path of the form ("Je connais son nom", #103 PR 3) searches
species with iNaturalist's taxa autocomplete: a common name or a Latin name
typed by hand comes back as clean Latin names, with a French common name and
the photo that already comes with each taxon. Unlike the photo lookup, a
search that cannot be answered is told (``RechercheIndisponible``): the form
then falls back on the typed text.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout, as_completed
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from agentjardinier import __version__
from agentjardinier.species import normaliser

logger = logging.getLogger(__name__)

INATURALIST_TAXA_URL = "https://api.inaturalist.org/v1/taxa"
INATURALIST_AUTOCOMPLETE_URL = "https://api.inaturalist.org/v1/taxa/autocomplete"
INATURALIST_PLANTAE = "47126"  # taxon id of the plant kingdom
SEARCH_LIMIT = 6
WIKIPEDIA_SUMMARY_URL = "https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
WIKIPEDIA_LANGS = ("fr", "en")
REQUEST_TIMEOUT_S = 3.0
# The photos of the candidates are looked up together: this bounds the wait.
DEADLINE_S = 5.0
USER_AGENT = f"AgentJardinier/{__version__}"


@dataclass(frozen=True)
class ImageRef:
    url: str
    credit: str | None


_cache: dict[str, ImageRef] = {}
_cache_lock = threading.Lock()


def _same_name(a: str, b: str) -> bool:
    return normaliser(a) == normaliser(b) != ""


def _photo(taxon: dict) -> ImageRef | None:
    photo = taxon.get("default_photo") or {}
    url = photo.get("medium_url") or photo.get("url")
    if isinstance(url, str) and url:
        attribution = photo.get("attribution")
        return ImageRef(url, attribution if isinstance(attribution, str) else None)
    return None


def _inaturalist(client: httpx.Client, binome: str) -> ImageRef | None:
    response = client.get(
        INATURALIST_TAXA_URL, params={"q": binome, "per_page": 5, "is_active": "true"}
    )
    response.raise_for_status()
    for taxon in response.json().get("results", []):
        noms = (taxon.get("name"), taxon.get("matched_term"))
        if not any(isinstance(n, str) and _same_name(n, binome) for n in noms):
            continue
        image = _photo(taxon)
        if image is not None:
            return image
    return None


def _wikipedia(client: httpx.Client, binome: str) -> ImageRef | None:
    titre = quote(binome.capitalize().replace(" ", "_"), safe="")
    for lang in WIKIPEDIA_LANGS:
        response = client.get(WIKIPEDIA_SUMMARY_URL.format(lang=lang, title=titre))
        if response.status_code == 404:
            continue
        response.raise_for_status()
        page = response.json()
        # A disambiguation page or a page without lead image is no answer.
        if page.get("type") != "standard":
            continue
        url = (page.get("thumbnail") or {}).get("source")
        if isinstance(url, str) and url:
            return ImageRef(url, f"Wikipédia ({lang}) : {page.get('title', binome)}")
    return None


def _lookup(client: httpx.Client, espece: str) -> ImageRef | None:
    binome = normaliser(espece)
    if binome == "":
        return None
    with _cache_lock:
        hit = _cache.get(binome)
    if hit is not None:
        return hit
    for source in (_inaturalist, _wikipedia):
        try:
            found = source(client, binome)
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            # Class only: a source being down must never reach the user.
            logger.warning("Reference photo via %s failed: %s", source.__name__, type(exc).__name__)
            continue
        if found is not None:
            with _cache_lock:
                _cache[binome] = found
            return found
    return None


def resolve_images(
    especes: Iterable[str], *, transport: httpx.BaseTransport | None = None
) -> dict[str, ImageRef | None]:
    """One reference photo (or None) per species name, looked up in parallel.

    Bounded by ``DEADLINE_S``: a candidate whose lookup is still running by
    then is simply returned without an image. Never raises.
    """
    noms = list(dict.fromkeys(especes))
    resultats: dict[str, ImageRef | None] = {nom: None for nom in noms}
    if not noms:
        return resultats
    client = httpx.Client(
        timeout=REQUEST_TIMEOUT_S,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        transport=transport,
    )
    pool = ThreadPoolExecutor(max_workers=len(noms))
    try:
        futures = {pool.submit(_lookup, client, nom): nom for nom in noms}
        try:
            for future in as_completed(futures, timeout=DEADLINE_S):
                try:
                    resultats[futures[future]] = future.result()
                except Exception as exc:  # noqa: BLE001 - a photo is a bonus, never an error
                    logger.warning("Reference photo lookup crashed: %s", type(exc).__name__)
        except FutureTimeout:
            logger.warning("Reference photo lookup hit the %s s deadline", DEADLINE_S)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        client.close()
    return resultats


@dataclass(frozen=True)
class EspeceTrouvee:
    espece: str
    nom_courant: str | None
    image: ImageRef | None


class RechercheIndisponible(Exception):
    """iNaturalist could not answer the species search (down, slow, garbled)."""


def rechercher_especes(
    requete: str, *, transport: httpx.BaseTransport | None = None
) -> list[EspeceTrouvee]:
    """Plant species (and genera) matching a typed name, common or Latin.

    Raises ``RechercheIndisponible`` when the source cannot answer; an
    unknown name is simply an empty list.
    """
    texte = requete.strip()
    if len(texte) < 2:
        return []
    try:
        with httpx.Client(
            timeout=REQUEST_TIMEOUT_S,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            transport=transport,
        ) as client:
            response = client.get(
                INATURALIST_AUTOCOMPLETE_URL,
                params={
                    "q": texte,
                    "taxon_id": INATURALIST_PLANTAE,
                    "rank": "species,genus,hybrid",
                    "locale": "fr",
                    "per_page": SEARCH_LIMIT,
                    "is_active": "true",
                },
            )
            response.raise_for_status()
            resultats = response.json().get("results", [])
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        logger.warning("Species search failed: %s", type(exc).__name__)
        raise RechercheIndisponible(type(exc).__name__) from exc
    trouvees: list[EspeceTrouvee] = []
    for taxon in resultats:
        nom = taxon.get("name")
        if not isinstance(nom, str) or not nom.strip():
            continue
        courant = taxon.get("preferred_common_name")
        trouvees.append(
            EspeceTrouvee(
                espece=nom.strip(),
                nom_courant=courant.strip() if isinstance(courant, str) and courant.strip() else None,
                image=_photo(taxon),
            )
        )
    return trouvees
