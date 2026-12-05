"""Frozen evaluation export (ADR 0011, issue #23): zero network, tmp_path DBs."""

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from agentjardinier import export
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.evaluation import evaluation_payload

DEBUT = date(2026, 12, 2)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    """A store whose polling and Hermes jobs ran every 12 h: no interruption."""
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    instant = datetime(2026, 12, 2, tzinfo=UTC)
    while instant < datetime(2027, 3, 20, tzinfo=UTC):
        store.create_light_reading(instant, "sombre", "below_horizon", None, None)
        store.record_job_call("get_pending_alerts", instant.isoformat())
        instant += timedelta(hours=12)
    return store


def _sollicitation(store: SqliteSnapshotStore) -> int:
    return store.create_sollicitation(
        type_="alerte_etat",
        plante="Grand Pothos",
        cle="alerte_etat:Grand Pothos:air_sec",
        texte="Air sec au salon.",
        envoyee_le="2027-01-10T08:00:00+00:00",
        actionnable=True,
    )


def test_the_note_in_force_at_the_end_of_the_catch_up_wins(tmp_path):
    store = _store(tmp_path)
    sid = _sollicitation(store)
    # Pertinent during the catch-up, re-rated after it: the later note is ignored.
    store.create_notation("sollicitation", sid, "pertinent", None, "ui", "2027-03-05T10:00:00+00:00")
    store.create_notation("sollicitation", sid, "non_pertinent", None, "ui", "2027-03-12T10:00:00+00:00")
    now = datetime(2027, 3, 20, tzinfo=UTC)
    payload = evaluation_payload(store, DEBUT, now)
    assert payload["statut"] == "terminee"
    assert payload["fin_rattrapage"] == "2027-03-09T00:00:00+00:00"
    assert (payload["s1"]["notees"], payload["s1"]["pertinents"]) == (1, 1)


def test_export_writes_json_and_its_sha256(tmp_path):
    store = _store(tmp_path)
    _sollicitation(store)
    store.create_incident(
        type_="cycle_ha",
        source="app",
        canal="app",
        detail="HA indisponible",
        survenu_le="2027-01-11T03:00:00+00:00",
        enregistre_le="2027-01-11T03:00:00+00:00",
    )
    now = datetime(2027, 3, 9, 6, 30, tzinfo=UTC)
    chemin, empreinte = export.exporter(store, DEBUT, now, tmp_path / "exports")
    assert chemin.name == "evaluation-20270309T063000Z.json"
    contenu = chemin.read_bytes()
    assert hashlib.sha256(contenu).hexdigest() == empreinte
    assert (tmp_path / "exports" / "evaluation-20270309T063000Z.json.sha256").read_text(
        encoding="utf-8"
    ) == f"{empreinte}  {chemin.name}\n"
    document = json.loads(contenu)
    assert document["genere_le"] == now.isoformat()
    assert document["evaluation"]["statut"] == "terminee"
    assert [i["detail"] for i in document["incidents"]] == ["HA indisponible"]
    assert document["evaluation"]["couts"]["appels"] == 0


def test_export_details_the_confirmed_cases_with_their_prompt(tmp_path):
    store = _store(tmp_path)
    facteurs = {"Grand Pothos": {"familles": ["climat", "meteo"]}}
    conseil = store.create_advice(
        plante=None,
        maillon="zai:glm-4.7-flash",
        texte="Éloigne le pothos de la fenêtre.",
        horodatage="2027-01-15T08:00:00+00:00",
        origine="demande",
        prompt="Aujourd'hui : 2027-01-15. Météo hors plage : gel.",
        facteurs=facteurs,
    )
    store.create_cas(conseil, "gel dehors et air sec dedans", "2027-01-16T08:00:00+00:00")
    chemin, _ = export.exporter(store, DEBUT, datetime(2027, 3, 9, tzinfo=UTC), tmp_path / "exports")
    cas = json.loads(chemin.read_bytes())["cas_s4"]
    assert cas == [
        {
            "ref": f"C{conseil}",
            "raison": "gel dehors et air sec dedans",
            "confirme_le": "2027-01-16T08:00:00+00:00",
            "texte": "Éloigne le pothos de la fenêtre.",
            "prompt": "Aujourd'hui : 2027-01-15. Météo hors plage : gel.",
            "facteurs": facteurs,
        }
    ]


def test_export_refuses_a_period_that_has_not_started(tmp_path):
    with pytest.raises(export.ExportError, match="EVALUATION_START"):
        export.exporter(_store(tmp_path), None, datetime(2027, 3, 9, tzinfo=UTC), tmp_path / "x")
