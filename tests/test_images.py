"""Reference photos of the species candidates (issue #103, PR 2).

Zero network: httpx.MockTransport answers with the real iNaturalist and
Wikipedia payloads recorded on 2026-12-06 (tests/fixtures; the photographer
is anonymised). Cache and deadline are exercised on synthetic answers.
"""

import json
import time
from pathlib import Path

import httpx
import pytest

from agentjardinier import images
from agentjardinier.images import ImageRef, RechercheIndisponible, rechercher_especes, resolve_images

FIXTURES = Path(__file__).parent / "fixtures"
INAT = json.loads((FIXTURES / "inaturalist_taxa_epipremnum_aureum.json").read_text(encoding="utf-8"))
WIKI = json.loads((FIXTURES / "wikipedia_summary_epipremnum_aureum.json").read_text(encoding="utf-8"))
INAT_EMPTY = {"total_results": 0, "page": 1, "per_page": 5, "results": []}


@pytest.fixture(autouse=True)
def _empty_cache():
    images._cache.clear()
    yield
    images._cache.clear()


def _transport(inat=None, wiki=None, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(request.url))
        if request.url.host == "api.inaturalist.org":
            return httpx.Response(200, json=INAT_EMPTY if inat is None else inat)
        if request.url.host.endswith("wikipedia.org"):
            return httpx.Response(404) if wiki is None else httpx.Response(200, json=wiki)
        raise AssertionError(f"unexpected host {request.url.host}")

    return httpx.MockTransport(handler)


def test_inaturalist_gives_the_species_photo_and_its_credit():
    seen: list[str] = []
    out = resolve_images(["Epipremnum aureum"], transport=_transport(inat=INAT, seen=seen))
    ref = out["Epipremnum aureum"]
    assert ref == ImageRef(
        "https://static.inaturalist.org/photos/100110119/medium.jpg",
        "(c) Jane Doe, all rights reserved, uploaded by Jane Doe",
    )
    assert len(seen) == 1 and "q=epipremnum+aureum" in seen[0]  # no need to go further


def test_a_cultivar_looks_up_its_species():
    out = resolve_images(["Epipremnum aureum 'Neon'"], transport=_transport(inat=INAT))
    assert out["Epipremnum aureum 'Neon'"] is not None


def test_a_taxon_with_another_name_is_not_taken_for_the_candidate():
    # iNaturalist's top hit for a fuzzy query may be a different plant: no photo, never a wrong one.
    out = resolve_images(["Scindapsus pictus"], transport=_transport(inat=INAT))
    assert out["Scindapsus pictus"] is None


def test_a_registered_synonym_matches():
    synonyme = json.loads(json.dumps(INAT))
    synonyme["results"][0]["name"] = "Epipremnum aureum"
    synonyme["results"][0]["matched_term"] = "Pothos aureus"
    out = resolve_images(["Pothos aureus"], transport=_transport(inat=synonyme))
    assert out["Pothos aureus"] is not None


def test_wikipedia_takes_over_when_inaturalist_has_nothing():
    seen: list[str] = []
    out = resolve_images(["Epipremnum aureum"], transport=_transport(wiki=WIKI, seen=seen))
    ref = out["Epipremnum aureum"]
    assert ref is not None
    assert ref.url.startswith("https://upload.wikimedia.org/") or ref.url.startswith("https://thumb.wikimedia.org/")
    assert ref.credit == "Wikipédia (fr) : Epipremnum aureum"
    assert any("fr.wikipedia.org" in u and "Epipremnum_aureum" in u for u in seen)


def test_a_disambiguation_page_is_no_answer():
    page = {**WIKI, "type": "disambiguation"}
    out = resolve_images(["Epipremnum aureum"], transport=_transport(wiki=page))
    assert out["Epipremnum aureum"] is None


def test_every_source_failing_gives_none_not_an_error():
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timeout", request=request)

    out = resolve_images(["Epipremnum aureum", "Monstera deliciosa"], transport=httpx.MockTransport(down))
    assert out == {"Epipremnum aureum": None, "Monstera deliciosa": None}


def test_a_5xx_source_falls_through_to_the_next():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.inaturalist.org":
            return httpx.Response(503)
        return httpx.Response(200, json=WIKI)

    out = resolve_images(["Epipremnum aureum"], transport=httpx.MockTransport(handler))
    assert out["Epipremnum aureum"] is not None


def test_a_hit_is_cached_by_species_but_a_miss_is_not():
    seen: list[str] = []
    resolve_images(["Epipremnum aureum"], transport=_transport(inat=INAT, seen=seen))
    resolve_images(["Epipremnum aureum 'Marble Queen'"], transport=_transport(inat=INAT, seen=seen))
    assert len(seen) == 1  # the second candidate, same species, came from the cache

    manque: list[str] = []
    resolve_images(["Planta inventa"], transport=_transport(seen=manque))
    resolve_images(["Planta inventa"], transport=_transport(seen=manque))
    assert len(manque) > 2  # looked up again each time


def test_the_deadline_returns_what_is_ready_and_drops_the_rest(monkeypatch):
    monkeypatch.setattr(images, "DEADLINE_S", 0.3)

    def handler(request: httpx.Request) -> httpx.Response:
        if "monstera" in str(request.url).lower():
            time.sleep(1.0)
        return httpx.Response(200, json=INAT)

    start = time.monotonic()
    out = resolve_images(["Epipremnum aureum", "Monstera deliciosa"], transport=httpx.MockTransport(handler))
    assert time.monotonic() - start < 0.9
    assert out["Epipremnum aureum"] is not None
    assert out["Monstera deliciosa"] is None


def test_no_names_means_no_lookup():
    assert resolve_images([]) == {}


# --- Species search (manual path, #103 PR 3) ------------------------------

AUTOCOMPLETE = json.loads(
    (FIXTURES / "inaturalist_autocomplete_arum.json").read_text(encoding="utf-8")
)


def test_search_turns_a_common_name_into_clean_latin_names_with_photos():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=AUTOCOMPLETE)

    trouvees = rechercher_especes("arum", transport=httpx.MockTransport(handler))
    assert [t.espece for t in trouvees][:2] == ["Arum", "Arum italicum"]
    italicum = trouvees[1]
    assert italicum.nom_courant == "Gouet d'Italie"
    assert italicum.image is not None and italicum.image.url.lower().endswith("/medium.jpg")
    assert trouvees[0].nom_courant is None  # the genus has no French name
    params = seen[0].url.params
    assert params["q"] == "arum" and params["taxon_id"] == "47126" and params["locale"] == "fr"


def test_search_ignores_a_too_short_text_without_calling_out():
    def boom(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no call expected")

    assert rechercher_especes(" a ", transport=httpx.MockTransport(boom)) == []


def test_search_unknown_name_is_an_empty_list():
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=INAT_EMPTY))
    assert rechercher_especes("zzzzqx", transport=transport) == []


@pytest.mark.parametrize("reponse", [httpx.Response(503), httpx.Response(200, text="<html>nope</html>")])
def test_search_that_cannot_be_answered_is_told(reponse):
    with pytest.raises(RechercheIndisponible):
        rechercher_especes("arum", transport=httpx.MockTransport(lambda r: reponse))
