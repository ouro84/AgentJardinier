"""Rating the Avis de l'expert, outside S1-S4 (ADR 0012, issue #110, PR 5).

Zero network: the evaluation is pure, the store lives in pytest tmp_path.
"""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier import avis
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.evaluation import Donnees, evaluation_payload, evaluer
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.journal import JournalError, JournalNotFound, noter, parse_reference, reference
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parent.parent
DEBUT = datetime(2026, 12, 7, tzinfo=UTC)
HEADERS = {"Authorization": "Bearer api-token-value"}


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _horaire(debut: datetime, fin: datetime) -> list[str]:
    stamps, t = [], debut
    while t < fin:
        stamps.append(_iso(t))
        t += timedelta(hours=1)
    return stamps


def _a(aid: int, jour: int = 1, statut: str = "avis") -> dict:
    return {
        "id": aid,
        "plante": "Grand Pothos",
        "question": f"Question {aid}",
        "texte": f"Avis {aid}",
        "statut": statut,
        "cree_le": _iso(DEBUT + timedelta(days=jour, hours=10)),
    }


def _note(valeur: str, motif: str | None = None, quand: datetime = DEBUT + timedelta(days=2)) -> dict:
    return {"note": valeur, "motif": motif, "canal": "ui", "notee_le": _iso(quand)}


def _donnees(now: datetime, **kwargs) -> Donnees:
    base = {
        "sollicitations": [
            {
                "id": 1,
                "type": "alerte_etat",
                "plante": "Grand Pothos",
                "texte": "Alerte",
                "envoyee_le": _iso(DEBUT + timedelta(days=1)),
                "actionnable": True,
            }
        ],
        "conseils": [],
        "notations_s": {1: _note("pertinent")},
        "notations_c": {},
        "conseils_facteurs": [],
        "cas": {},
        "cycles": _horaire(DEBUT, now),
        "jobs": _horaire(DEBUT, now),
    }
    base.update(kwargs)
    return Donnees(**base)


# --- the Notation ------------------------------------------------------------


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def _avis_row(store, **over) -> int:
    fields = dict(
        fil="f1",
        plante="Grand Pothos",
        question="Des taches ?",
        statut="avis",
        texte="Avis.",
        observations=None,
        certitude=None,
        photo_lue=False,
        maillon_vision=None,
        maillon_texte="zai:glm-4.7-flash",
        canal="ui",
        cree_le=_iso(DEBUT + timedelta(days=1)),
    )
    fields.update(over)
    return store.create_avis(**fields)


def test_an_avis_is_rated_like_the_other_items_with_an_A_reference(tmp_path):
    store = _store(tmp_path)
    avis_id = _avis_row(store)
    result = noter(store, "avis", avis_id, "pertinent", None, "ui", _iso(DEBUT))
    assert result["ref"] == f"A{avis_id}"
    assert store.latest_notations("avis", [avis_id])[avis_id]["note"] == "pertinent"


def test_the_latest_notation_of_an_avis_wins_and_dangereux_needs_a_motif(tmp_path):
    store = _store(tmp_path)
    avis_id = _avis_row(store)
    noter(store, "avis", avis_id, "pertinent", None, "ui", _iso(DEBUT))
    with pytest.raises(JournalError):
        noter(store, "avis", avis_id, "dangereux", "  ", "ui", _iso(DEBUT))
    noter(store, "avis", avis_id, "dangereux", "traitement toxique proposé", "ui", _iso(DEBUT))
    assert store.latest_notations("avis", [avis_id])[avis_id]["note"] == "dangereux"


def test_an_unknown_avis_is_refused(tmp_path):
    with pytest.raises(JournalNotFound):
        noter(_store(tmp_path), "avis", 99, "pertinent", None, "ui", _iso(DEBUT))


def test_hermes_never_reads_an_avis_reference():
    assert reference("avis", 7) == "A7"
    with pytest.raises(JournalError):
        parse_reference("réf. A7")


# --- outside S1-S4 -----------------------------------------------------------


def test_avis_never_move_s1_nor_s2():
    now = DEBUT + timedelta(days=10)
    sans = evaluer(DEBUT, now, _donnees(now))
    avec = evaluer(
        DEBUT,
        now,
        _donnees(
            now,
            avis=[_a(1), _a(2), _a(3)],
            notations_a={1: _note("dangereux", "produit chimique"), 2: _note("non_pertinent")},
        ),
    )
    for critere in ("s1", "s2", "s3", "s4"):
        assert avec[critere] == sans[critere]
    assert avec["s2"]["valeur"] == 0  # a dangerous Avis is not an S2 dossier


def test_the_avis_summary_and_its_dangerous_dossier():
    now = DEBUT + timedelta(days=10)
    payload = evaluer(
        DEBUT,
        now,
        _donnees(
            now,
            avis=[_a(1), _a(2), _a(3), _a(4, statut="oriente")],
            notations_a={
                1: _note("pertinent"),
                2: _note("dangereux", "propose un fongicide"),
            },
        ),
    )["avis"]
    assert payload["hors_s1_s4"] is True
    assert (payload["servis"], payload["orientes"], payload["notees"]) == (4, 1, 2)
    assert payload["pertinents"] == 1 and payload["a_noter"] == 2
    assert payload["part"] == 0.5
    [dossier] = payload["dossiers_dangereux"]
    assert dossier["ref"] == "A2" and dossier["motif"] == "propose un fongicide"
    assert dossier["question"] == "Question 2"


def test_avis_outside_the_period_or_rated_after_the_catch_up_are_ignored():
    now = DEBUT + timedelta(days=200)  # catch-up long over
    tard = _note("pertinent", quand=datetime(2027, 6, 1, tzinfo=UTC))
    payload = evaluer(
        DEBUT,
        now,
        _donnees(now, avis=[_a(1, jour=1), _a(2, jour=150)], notations_a={1: tard}),
    )["avis"]
    assert payload["servis"] == 1  # the Avis of day 150 is after the end
    assert payload["notees"] == 0  # the Notation came after the catch-up


def test_without_any_avis_the_summary_is_empty_not_missing():
    now = DEBUT + timedelta(days=10)
    payload = evaluer(DEBUT, now, _donnees(now))["avis"]
    assert payload["servis"] == 0 and payload["part"] is None
    assert payload["dossiers_dangereux"] == []


def test_the_payload_reads_the_avis_and_their_notations_from_the_store(tmp_path):
    store = _store(tmp_path)
    avis_id = _avis_row(store)
    noter(store, "avis", avis_id, "pertinent", None, "ui", _iso(DEBUT + timedelta(days=2)))
    now = DEBUT + timedelta(days=3)
    payload = evaluation_payload(store, date(2026, 12, 7), now)
    assert payload["avis"]["servis"] == 1 and payload["avis"]["pertinents"] == 1
    assert payload["s1"]["servis"] == 0  # no Sollicitation, no Conseil: S1 still empty


# --- endpoints ---------------------------------------------------------------


@pytest.fixture
def client(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    store = _store(tmp_path)
    inventory = Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(),
                lumiere="moyen",
                groupe="A",
                arrosage="signal sec",
                saisonnalite="repos d'hiver",
            )
        ]
    )
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        inventory,
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
    )
    return TestClient(app), store


def test_the_journal_lists_the_avis_apart_and_keeps_the_stats_clean(client):
    http, store = client
    avis_id = _avis_row(store, statut="oriente", texte=avis.MESSAGE_ORIENTATION)
    journal = http.get("/solicitations", headers=HEADERS).json()
    [item] = journal["avis"]
    assert item["ref"] == f"A{avis_id}" and item["statut"] == "oriente"
    assert item["notation"] is None
    assert journal["stats_avis"] == {"notees": 0, "pertinents": 0, "dangereux": 0, "a_noter": 1}
    assert journal["stats"]["a_noter"] == 0  # the Journal's S1 counts ignore the Avis


def test_rating_an_avis_from_the_ui(client):
    http, store = client
    avis_id = _avis_row(store)
    response = http.post(
        "/notations",
        headers=HEADERS,
        json={"cible": "avis", "id": avis_id, "note": "dangereux", "motif": "propose un fongicide"},
    )
    assert response.status_code == 201 and response.json()["ref"] == f"A{avis_id}"
    journal = http.get("/solicitations", headers=HEADERS).json()
    assert journal["avis"][0]["notation"]["note"] == "dangereux"
    assert journal["stats_avis"]["dangereux"] == 1
    assert journal["stats"]["dangereux"] == 0
    missing = http.post("/notations", headers=HEADERS, json={"cible": "avis", "id": 999, "note": "pertinent"})
    assert missing.status_code == 404
