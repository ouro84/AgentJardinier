"""The app opens every source Hermes cites (ADR 0009, issue #65).

respx-mocked: zero network.
"""

import httpx
import pytest
import respx

from agentjardinier.source_check import verifier_fiche, verifier_source
from agentjardinier.species import SpeciesError

URL = "https://www.rhs.org.uk/plants/peperomia/growing-guide"
NOMS = ("Peperomia obtusifolia", "Peperomia magnoliifolia")
EXTRAIT = "Water when the top inch of the compost is dry."
PAGE = (
    "<html><body><h1>Baby rubber plant</h1><p><em>Peperomia</em> <em>obtusifolia</em> is a "
    "compact houseplant with thick leaves.</p><p>Water when the top inch of the compost is "
    "dry.</p>" + "<p>More growing advice for houseplants.</p>" * 10 + "</body></html>"
)


def _check(response: httpx.Response | Exception, extrait: str = EXTRAIT):
    with respx.mock(assert_all_called=True) as mock:
        route = mock.get(URL)
        if isinstance(response, Exception):
            route.side_effect = response
        else:
            route.return_value = response
        with httpx.Client() as client:
            return verifier_source(client, URL, NOMS, extrait)


def test_page_naming_the_species_is_verified():
    verdict = _check(httpx.Response(200, html=PAGE))
    assert verdict.statut == "verifiee"


def test_page_holding_only_the_extract_is_verified():
    page = PAGE.replace("<em>Peperomia</em> <em>obtusifolia</em>", "This plant")
    assert _check(httpx.Response(200, html=page)).statut == "verifiee"


def test_page_holding_a_synonym_is_verified():
    page = PAGE.replace("obtusifolia", "magnoliifolia")
    assert _check(httpx.Response(200, html=page), extrait="absent").statut == "verifiee"


def test_page_without_name_nor_extract_is_refused():
    page = PAGE.replace("<em>Peperomia</em> <em>obtusifolia</em>", "Ficus lyrata")
    verdict = _check(httpx.Response(200, html=page), extrait="Never quoted here.")
    assert verdict.statut == "refusee"
    assert "nom" in verdict.raison


@pytest.mark.parametrize("status", [404, 410])
def test_missing_page_is_refused(status):
    verdict = _check(httpx.Response(status))
    assert verdict.statut == "refusee"
    assert str(status) in verdict.raison


def test_unknown_host_is_refused():
    verdict = _check(httpx.ConnectError("Name or service not known"))
    assert verdict.statut == "refusee"


@pytest.mark.parametrize("status", [401, 403, 429, 503])
def test_page_blocking_robots_is_unverifiable(status):
    assert _check(httpx.Response(status)).statut == "non_verifiable"


def test_timeout_is_unverifiable():
    assert _check(httpx.ReadTimeout("slow")).statut == "non_verifiable"


def test_pdf_is_unverifiable():
    response = httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"})
    assert _check(response).statut == "non_verifiable"


def test_near_empty_page_rendered_by_script_is_unverifiable():
    assert _check(httpx.Response(200, html="<html><div id=app></div></html>")).statut == (
        "non_verifiable"
    )


def test_name_matching_ignores_case_accents_and_markup():
    page = PAGE.replace("<em>Peperomia</em> <em>obtusifolia</em>", "PEPEROMIA\n  OBTUSIFOLIA")
    assert _check(httpx.Response(200, html=page), extrait="absent").statut == "verifiee"


# --- The whole fiche: statuses are set, a refused source refuses the fiche ---


def _brut(urls: list[str]) -> dict:
    return {
        "espece": "Peperomia obtusifolia",
        "synonymes": ["Peperomia magnoliifolia"],
        "sources": [
            {"url": url, "extrait": EXTRAIT, "consulte_le": "2026-11-30", "verification": "verifiee"}
            for url in urls
        ],
    }


def test_verifier_fiche_sets_each_status_and_ignores_the_given_one():
    other = "https://extension.umn.edu/houseplants/peperomia"
    with respx.mock() as mock:
        mock.get(URL).return_value = httpx.Response(200, html=PAGE)
        mock.get(other).return_value = httpx.Response(403)
        with httpx.Client() as client:
            brut = verifier_fiche(client, _brut([URL, other]))
    assert [s["verification"] for s in brut["sources"]] == ["verifiee", "non_verifiable"]


def test_verifier_fiche_refuses_on_any_refused_source():
    dead = "https://extension.umn.edu/invented"
    with respx.mock() as mock:
        mock.get(URL).return_value = httpx.Response(200, html=PAGE)
        mock.get(dead).return_value = httpx.Response(404)
        with httpx.Client() as client, pytest.raises(SpeciesError, match="invented"):
            verifier_fiche(client, _brut([URL, dead]))


def test_verifier_fiche_leaves_bare_url_sources_to_the_contract():
    with httpx.Client() as client, pytest.raises(SpeciesError, match="extrait"):
        verifier_fiche(client, {"espece": "Peperomia obtusifolia", "sources": [URL]})
