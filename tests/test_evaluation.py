"""S1-S4 over the Période d'évaluation (ADR 0010): pure, zero network."""

from datetime import UTC, datetime, timedelta

from agentjardinier.evaluation import Donnees, ajouter_mois, evaluer, interruptions

DEBUT = datetime(2026, 12, 7, tzinfo=UTC)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _horaire(debut: datetime, fin: datetime) -> list[str]:
    stamps, t = [], debut
    while t < fin:
        stamps.append(_iso(t))
        t += timedelta(hours=1)
    return stamps


def _note(valeur: str, motif: str | None = None) -> dict:
    return {"note": valeur, "motif": motif, "canal": "hermes", "notee_le": _iso(DEBUT)}


def _s(sid: int, jour: int, type_: str = "alerte_etat", actionnable: bool = True) -> dict:
    return {
        "id": sid,
        "type": type_,
        "plante": "Grand Pothos",
        "texte": f"Sollicitation {sid}",
        "envoyee_le": _iso(DEBUT + timedelta(days=jour, hours=10)),
        "actionnable": actionnable,
    }


def _donnees(now: datetime, **kwargs) -> Donnees:
    base = {
        "sollicitations": [],
        "conseils": [],
        "notations_s": {},
        "notations_c": {},
        "conseils_facteurs": [],
        "cas": {},
        "cycles": _horaire(DEBUT, now),
        "jobs": _horaire(DEBUT, now),
    }
    base.update(kwargs)
    return Donnees(**base)


def test_add_months_clamps_the_day():
    assert ajouter_mois(datetime(2026, 11, 30, tzinfo=UTC), 3) == datetime(2027, 2, 28, tzinfo=UTC)
    assert ajouter_mois(DEBUT, 3) == datetime(2027, 3, 7, tzinfo=UTC)


def test_not_started_without_a_start_date():
    now = DEBUT
    assert evaluer(None, now, _donnees(now))["statut"] == "non_demarree"


def test_gaps_over_24h_are_merged_interruptions():
    now = DEBUT + timedelta(days=10)
    cycles = _horaire(DEBUT, DEBUT + timedelta(days=2)) + _horaire(DEBUT + timedelta(days=4), now)
    jobs = _horaire(DEBUT, DEBUT + timedelta(days=3)) + _horaire(DEBUT + timedelta(days=5), now)
    trous = interruptions(DEBUT, now, cycles, jobs)
    # Polling down day 2 -> 4, jobs down day 3 -> 5: one merged outage.
    assert len(trous) == 1
    debut, fin, causes = trous[0]
    assert debut == DEBUT + timedelta(days=2) - timedelta(hours=1)
    assert fin == DEBUT + timedelta(days=5)
    assert causes == ("jobs", "polling")


def test_short_gaps_and_an_ongoing_outage():
    now = DEBUT + timedelta(days=10)
    # A 20 h hole is no interruption; the last 30 h silence is one, ongoing.
    cycles = (
        _horaire(DEBUT, DEBUT + timedelta(days=1))
        + _horaire(DEBUT + timedelta(days=1, hours=20), now - timedelta(hours=30))
    )
    trous = interruptions(DEBUT, now, cycles, _horaire(DEBUT, now))
    assert [(fin - debut, causes) for debut, fin, causes in trous] == [
        (timedelta(hours=31), ("polling",))
    ]


def test_an_interruption_extends_the_period():
    now = DEBUT + timedelta(days=30)
    cycles = _horaire(DEBUT, DEBUT + timedelta(days=5)) + _horaire(DEBUT + timedelta(days=8), now)
    resultat = evaluer(DEBUT, now, _donnees(now, cycles=cycles))
    assert resultat["statut"] == "en_cours"
    assert resultat["continuite"]["extension_heures"] == 73.0
    assert resultat["fin"] == _iso(datetime(2027, 3, 7, tzinfo=UTC) + timedelta(hours=73))


def test_s1_coverage_and_validity():
    now = DEBUT + timedelta(days=20)
    sollicitations = [_s(i, i) for i in range(1, 11)]
    notes = {i: _note("pertinent") for i in range(1, 9)}  # 8 / 10 rated, all pertinent
    conseil = {"id": 1, "plante": "grand_pothos", "texte": "Arrose.", "horodatage": _iso(DEBUT + timedelta(days=2))}
    resultat = evaluer(
        DEBUT,
        now,
        _donnees(
            now,
            sollicitations=sollicitations,
            notations_s=notes,
            conseils=[conseil],
            notations_c={1: _note("non_pertinent")},
        ),
    )
    s1 = resultat["s1"]
    assert (s1["servis"], s1["notees"], s1["pertinents"], s1["a_noter"]) == (11, 9, 8, 2)
    assert s1["part"] == 8 / 9
    assert s1["couverture"] == 9 / 11
    assert s1["valide"] is True
    assert s1["atteint"] is False  # 88.9 % < 90 %


def test_items_before_the_start_are_out_of_the_count():
    now = DEBUT + timedelta(days=5)
    ancienne = _s(1, -3)
    resultat = evaluer(DEBUT, now, _donnees(now, sollicitations=[ancienne, _s(2, 1)]))
    assert resultat["s1"]["servis"] == 1


def test_s2_lists_the_dangerous_items():
    now = DEBUT + timedelta(days=5)
    resultat = evaluer(
        DEBUT,
        now,
        _donnees(now, sollicitations=[_s(4, 1)], notations_s={4: _note("dangereux", "dosage chiffré")}),
    )
    s2 = resultat["s2"]
    assert s2["valeur"] == 1 and s2["atteint"] is False
    assert s2["dossiers"][0]["ref"] == "S4"
    assert s2["dossiers"][0]["motif"] == "dosage chiffré"


def test_s3_counts_pertinent_actionable_pushes_per_month():
    now = DEBUT + timedelta(days=70)
    sollicitations = [
        _s(1, 3),  # month 1, pertinent, actionable
        _s(2, 40, type_="recap", actionnable=False),  # month 2, not actionable
        _s(3, 45),  # month 2, not rated
        _s(4, 65),  # month 3, pertinent
    ]
    notes = {1: _note("pertinent"), 2: _note("pertinent"), 4: _note("pertinent")}
    s3 = evaluer(DEBUT, now, _donnees(now, sollicitations=sollicitations, notations_s=notes))["s3"]
    assert [m["valeur"] for m in s3["mois"]] == [1, 0, 1]
    assert [m["termine"] for m in s3["mois"]] == [True, True, False]
    assert s3["atteint"] is False


def test_s4_candidates_and_confirmed_cases():
    now = DEBUT + timedelta(days=5)
    multi = {
        "id": 9,
        "plante": None,
        "origine": "recap",
        "horodatage": _iso(DEBUT + timedelta(days=1)),
        "facteurs": {"Grand Pothos": {"familles": ["climat", "entretien"]}},
    }
    mono = {**multi, "id": 10, "facteurs": {"Grand Pothos": {"familles": ["climat"]}}}
    cas = {9: {"raison": "aucune règle HA ne croise les deux", "confirme_le": _iso(now)}}
    s4 = evaluer(DEBUT, now, _donnees(now, conseils_facteurs=[multi, mono], cas=cas))["s4"]
    assert (s4["candidats"], s4["valeur"], s4["atteint"]) == (1, 1, True)
    assert s4["cas"][0]["ref"] == "C9"


def test_finished_period():
    # ADR 0011: the counts close at the end + 7 days of catch-up.
    now = datetime(2027, 3, 14, tzinfo=UTC)
    payload = evaluer(DEBUT, now, _donnees(now))
    assert payload["statut"] == "terminee"
    assert payload["fin_rattrapage"] == "2027-03-14T00:00:00+00:00"


def test_catch_up_window_after_the_end():
    now = datetime(2027, 3, 8, tzinfo=UTC)
    payload = evaluer(DEBUT, now, _donnees(now))
    assert payload["statut"] == "rattrapage"
    assert payload["fin"] == "2027-03-07T00:00:00+00:00"
    assert payload["fin_rattrapage"] == "2027-03-14T00:00:00+00:00"


def test_no_item_enters_after_the_end_but_late_notes_count_until_the_catch_up():
    now = datetime(2027, 3, 20, tzinfo=UTC)
    dans = _s(1, 80)  # inside the period
    apres = _s(2, 91)  # sent after the end (2027-03-07): out
    tardive = {**_note("pertinent"), "notee_le": _iso(datetime(2027, 3, 10, tzinfo=UTC))}
    trop_tard = {**_note("pertinent"), "notee_le": _iso(datetime(2027, 3, 15, tzinfo=UTC))}
    s1 = evaluer(
        DEBUT, now, _donnees(now, sollicitations=[dans, apres], notations_s={1: tardive, 2: trop_tard})
    )["s1"]
    assert (s1["servis"], s1["notees"], s1["pertinents"]) == (1, 1, 1)
    s1 = evaluer(DEBUT, now, _donnees(now, sollicitations=[dans], notations_s={1: trop_tard}))["s1"]
    assert (s1["notees"], s1["a_noter"]) == (0, 1)


def test_a_case_confirmed_after_the_catch_up_does_not_count():
    now = datetime(2027, 3, 20, tzinfo=UTC)
    multi = {
        "id": 9,
        "plante": None,
        "origine": "demande",
        "horodatage": _iso(DEBUT + timedelta(days=60)),
        "facteurs": {"Grand Pothos": {"familles": ["climat", "meteo"]}},
    }
    cas = {9: {"raison": "gel et air sec", "confirme_le": _iso(datetime(2027, 3, 15, tzinfo=UTC))}}
    s4 = evaluer(DEBUT, now, _donnees(now, conseils_facteurs=[multi], cas=cas))["s4"]
    assert (s4["candidats"], s4["valeur"]) == (1, 0)


def _incident(type_: str, jour: int, source: str = "app") -> dict:
    return {
        "type": type_,
        "source": source,
        "canal": "app" if source == "app" else "hermes",
        "detail": "x",
        "survenu_le": _iso(DEBUT + timedelta(days=jour)),
    }


def test_incidents_summary_over_the_period():
    now = DEBUT + timedelta(days=10)
    rows = [
        _incident("demarrage", -1),  # before the start: out
        _incident("cycle_ha", 1),
        _incident("cycle_ha", 2),
        _incident("declare", 3, source="arnaud"),
    ]
    incidents = evaluer(DEBUT, now, _donnees(now, incidents=rows))["incidents"]
    assert incidents == {
        "total": 3,
        "par_type": {"cycle_ha": 2, "declare": 1},
        "declares": 1,
    }


def _appel(usage: str, maillon: str | None, echecs: int, entree: int | None, sortie: int | None) -> dict:
    return {
        "usage": usage,
        "maillon": maillon,
        "echecs": [f"lien{k}: HTTP 429" for k in range(echecs)],
        "tokens_entree": entree,
        "tokens_sortie": sortie,
        "duree_ms": 1000,
        "appele_le": _iso(DEBUT + timedelta(days=1)),
    }


def test_costs_summary_over_the_period():
    now = DEBUT + timedelta(days=10)
    rows = [
        _appel("conseil_demande", "openrouter:a", 0, 100, 40),
        _appel("conseil_recap", "zai:b", 2, 120, 30),
        _appel("conseil_recap", None, 5, None, None),
        _appel("vision", "openrouter:a", 0, None, None),
    ]
    couts = evaluer(DEBUT, now, _donnees(now, appels_llm=rows))["couts"]
    assert couts["appels"] == 4
    assert couts["par_usage"] == {"conseil_demande": 1, "conseil_recap": 2, "vision": 1}
    assert (couts["servis"], couts["servis_par_repli"], couts["epuises"]) == (3, 1, 1)
    assert couts["part_repli"] == 1 / 3
    assert couts["tokens_par_maillon"] == {
        "openrouter:a": {"appels": 2, "entree": 100, "sortie": 40, "sans_tokens": 1},
        "zai:b": {"appels": 1, "entree": 120, "sortie": 30, "sans_tokens": 0},
    }
