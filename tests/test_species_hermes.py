"""Fiche contract for Hermes-written revisions (ADR 0009, issue #65).

Zero network: the verification status of each source is given, as the MCP
write tool will set it after opening the URLs.
"""

import pytest

from agentjardinier.species import AUTEUR_HERMES, SourceCitee, SpeciesError, contenu_de, fiche_depuis_dict

DATE = "2026-11-30T10:00:00+00:00"


def _source(url: str, verification: str = "verifiee") -> dict:
    return {
        "url": url,
        "extrait": "Water when the top inch of the potting mix is dry.",
        "consulte_le": "2026-11-30",
        "verification": verification,
    }


def _brut(**overrides) -> dict:
    brut = {
        "espece": "Peperomia obtusifolia",
        "rang": "espece",
        "noms_communs": ["Pépéromia"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen indirect",
        "arrosage": "sec sur 2-3 cm",
        "saisonnalite": "repos hivernal",
        "exigences": {"froid": 12},
        "sources": [
            _source("https://www.rhs.org.uk/plants/peperomia/growing-guide"),
            _source("https://extension.umn.edu/houseplants/peperomia"),
        ],
    }
    brut.update(overrides)
    return brut


def test_hermes_fiche_keeps_cited_sources():
    fiche = fiche_depuis_dict(_brut(), auteur=AUTEUR_HERMES, revise_le=DATE)
    assert fiche.sources[0] == SourceCitee(
        url="https://www.rhs.org.uk/plants/peperomia/growing-guide",
        extrait="Water when the top inch of the potting mix is dry.",
        consulte_le="2026-11-30",
        verification="verifiee",
    )
    assert fiche.urls == (
        "https://www.rhs.org.uk/plants/peperomia/growing-guide",
        "https://extension.umn.edu/houseplants/peperomia",
    )


def test_seed_style_url_sources_stay_valid_for_the_seed():
    fiche = fiche_depuis_dict(
        _brut(sources=["https://example.org/fiche"]), auteur="amorce", revise_le=DATE
    )
    assert fiche.sources == (SourceCitee(url="https://example.org/fiche"),)


def test_hermes_fiche_needs_an_extract_per_source():
    sans_extrait = {**_source("https://extension.umn.edu/x"), "extrait": ""}
    with pytest.raises(SpeciesError, match="extrait"):
        fiche_depuis_dict(
            _brut(sources=[_source("https://www.rhs.org.uk/x"), sans_extrait]),
            auteur=AUTEUR_HERMES,
            revise_le=DATE,
        )


def test_hermes_fiche_refuses_a_bare_url_source():
    with pytest.raises(SpeciesError, match="extrait"):
        fiche_depuis_dict(
            _brut(sources=[_source("https://www.rhs.org.uk/x"), "https://extension.umn.edu/x"]),
            auteur=AUTEUR_HERMES,
            revise_le=DATE,
        )


def test_hermes_fiche_needs_two_distinct_domains():
    with pytest.raises(SpeciesError, match="domain"):
        fiche_depuis_dict(
            _brut(sources=[_source("https://www.rhs.org.uk/a"), _source("https://rhs.org.uk/b")]),
            auteur=AUTEUR_HERMES,
            revise_le=DATE,
        )


def test_hermes_fiche_needs_two_verified_sources():
    with pytest.raises(SpeciesError, match="verified"):
        fiche_depuis_dict(
            _brut(
                sources=[
                    _source("https://www.rhs.org.uk/a"),
                    _source("https://extension.umn.edu/b", verification="non_verifiable"),
                ]
            ),
            auteur=AUTEUR_HERMES,
            revise_le=DATE,
        )


def test_unverifiable_source_is_kept_beside_two_verified_ones():
    fiche = fiche_depuis_dict(
        _brut(
            sources=[
                _source("https://www.rhs.org.uk/a"),
                _source("https://extension.umn.edu/b"),
                _source("https://www.missouribotanicalgarden.org/c", "non_verifiable"),
            ]
        ),
        auteur=AUTEUR_HERMES,
        revise_le=DATE,
    )
    assert [s.verification for s in fiche.sources] == ["verifiee", "verifiee", "non_verifiable"]


def test_unknown_verification_status_is_refused():
    with pytest.raises(SpeciesError, match="verification"):
        fiche_depuis_dict(
            _brut(sources=[_source("https://www.rhs.org.uk/a", "peut-etre"), _source("https://x.org/b")]),
            auteur=AUTEUR_HERMES,
            revise_le=DATE,
        )


# --- Calendar fields (ADR 0009: the fiche overrides config/calendar.yaml) ---


def test_fiche_may_carry_exception_windows_and_guidance():
    fiche = fiche_depuis_dict(
        _brut(
            fenetres={"taille": [4], "bouturage": [5, 6, 7]},
            guidance={"fenetre": [11, 12], "texte": "pas d'engrais en hiver"},
        ),
        auteur=AUTEUR_HERMES,
        revise_le=DATE,
    )
    assert fiche.fenetres == {"taille": (4,), "bouturage": (5, 6, 7)}
    assert fiche.guidance is not None
    assert fiche.guidance.fenetre == (11, 12)
    assert fiche.guidance.texte == "pas d'engrais en hiver"


def test_fiche_without_calendar_fields_has_none():
    fiche = fiche_depuis_dict(_brut(), auteur=AUTEUR_HERMES, revise_le=DATE)
    assert fiche.fenetres == {}
    assert fiche.guidance is None


@pytest.mark.parametrize(
    "fenetres",
    [{"floraison": [4]}, {"taille": []}, {"taille": [13]}, {"taille": [4, 4]}, {"taille": "avril"}],
)
def test_bad_exception_windows_are_refused(fenetres):
    with pytest.raises(SpeciesError, match="fenetres"):
        fiche_depuis_dict(_brut(fenetres=fenetres), auteur=AUTEUR_HERMES, revise_le=DATE)


def test_guidance_needs_months_and_text():
    with pytest.raises(SpeciesError, match="guidance"):
        fiche_depuis_dict(
            _brut(guidance={"fenetre": [11], "texte": " "}), auteur=AUTEUR_HERMES, revise_le=DATE
        )


# --- Readable texts (feedback 2026-11-30): short French, evidence in sources ---


@pytest.mark.parametrize("champ", ["lumiere", "arrosage", "saisonnalite"])
def test_hermes_text_fields_stay_short(champ):
    with pytest.raises(SpeciesError, match=champ):
        fiche_depuis_dict(_brut(**{champ: "x" * 301}), auteur=AUTEUR_HERMES, revise_le=DATE)


def test_hermes_note_stays_short():
    with pytest.raises(SpeciesError, match="note"):
        fiche_depuis_dict(_brut(note="x" * 401), auteur=AUTEUR_HERMES, revise_le=DATE)


@pytest.mark.parametrize("citation", ["« keep moist »", '"keep moist"', "“keep moist”"])
def test_hermes_texts_carry_no_quotation(citation):
    with pytest.raises(SpeciesError, match="extrait"):
        fiche_depuis_dict(
            _brut(arrosage=f"garder frais (RHS : {citation})"), auteur=AUTEUR_HERMES, revise_le=DATE
        )


def test_seed_texts_keep_their_inline_quotes():
    fiche = fiche_depuis_dict(
        _brut(arrosage="sec (RHS : « keep just moist in winter »)", sources=["https://example.org/f"]),
        auteur="amorce",
        revise_le=DATE,
    )
    assert "«" in fiche.arrosage


# --- Outdoor species: winter text (ADR 0014 amendment, 2026-12-09) ---


def test_fiche_may_carry_a_winter_text_and_a_hardiness_threshold():
    fiche = fiche_depuis_dict(
        _brut(exigences={"froid": -5}, hivernage="Rustique en pleine terre ; en pot, à abriter de la pluie."),
        auteur=AUTEUR_HERMES,
        revise_le=DATE,
    )
    assert fiche.hivernage == "Rustique en pleine terre ; en pot, à abriter de la pluie."
    assert fiche.exigences["froid"] == -5.0
    assert contenu_de(fiche)["hivernage"] == fiche.hivernage


def test_fiche_without_winter_text_has_none():
    assert fiche_depuis_dict(_brut(), auteur=AUTEUR_HERMES, revise_le=DATE).hivernage is None
    assert fiche_depuis_dict(_brut(hivernage="  "), auteur=AUTEUR_HERMES, revise_le=DATE).hivernage is None


def test_hermes_winter_text_stays_short_and_unquoted():
    with pytest.raises(SpeciesError, match="hivernage"):
        fiche_depuis_dict(_brut(hivernage="x" * 301), auteur=AUTEUR_HERMES, revise_le=DATE)
    with pytest.raises(SpeciesError, match="hivernage"):
        fiche_depuis_dict(_brut(hivernage="« hardy to -5 »"), auteur=AUTEUR_HERMES, revise_le=DATE)


def test_winter_text_must_be_a_text():
    with pytest.raises(SpeciesError, match="hivernage"):
        fiche_depuis_dict(_brut(hivernage=["dehors"]), auteur=AUTEUR_HERMES, revise_le=DATE)


def test_the_served_schema_asks_for_the_winter_text():
    from agentjardinier.enrichment import SCHEMA_FICHE

    assert "hivernage" in SCHEMA_FICHE
