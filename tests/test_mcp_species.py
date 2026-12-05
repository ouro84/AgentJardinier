"""MCP tools of the sourced memory (ADR 0009, issue #65).

Zero network: the sources Hermes cites are served by respx, the MCP
transport runs in-process through TestClient.
"""

import json
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.enrichment import est_binome
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

HEADERS = {
    "Authorization": "Bearer api-token-value",
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "Host": "localhost",
}
REPO_ROOT = Path(__file__).resolve().parent.parent
RHS = "https://www.rhs.org.uk/plants/peperomia/growing-guide"
UMN = "https://extension.umn.edu/houseplants/peperomia"
PAGE = (
    "<html><body><p>Peperomia obtusifolia is a compact houseplant.</p>"
    + "<p>Water when the top inch of compost is dry.</p>" * 10
    + "</body></html>"
)


def _plant(id_: str, nom: str, espece: str) -> Plant:
    return Plant(
        id=id_, nom=nom, espece=espece, piece="climate.salon", exigences=PlantRequirements()
    )


@pytest.fixture
def harness(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    inventory = Inventory(
        [
            _plant("pothos", "Grand Pothos", "Epipremnum aureum"),
            _plant("pepe", "Pépé", "Peperomia obtusifolia"),
            _plant("serpent", "Serpent", "Langue de belle-mère"),
            _plant("monstre", "Monstre", "Monstera"),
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
    with TestClient(app) as client:
        yield store, app, client


def _call(client, name, arguments=None) -> dict:
    response = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        },
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    if "structuredContent" in result:
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


def _fiche(froid: int = 12) -> dict:
    source = {"extrait": "Water when the top inch of compost is dry.", "consulte_le": "2026-11-30"}
    return {
        "espece": "Peperomia obtusifolia",
        "rang": "espece",
        "noms_communs": ["Pépéromia"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen indirect (RHS)",
        "arrosage": "sec sur 2-3 cm (UMN)",
        "saisonnalite": "repos hivernal",
        "exigences": {"froid": froid},
        "sources": [{**source, "url": RHS}, {**source, "url": UMN}],
    }


def _write(client, fiche: dict) -> dict:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(RHS).return_value = httpx.Response(200, html=PAGE)
        mock.get(UMN).return_value = httpx.Response(200, html=PAGE)
        return _call(client, "write_species_fiche", {"fiche": fiche})


@pytest.mark.parametrize(
    ("nom", "attendu"),
    [
        ("Peperomia obtusifolia", True),
        ("Goeppertia spp.", True),
        ("Monstera", False),
        ("Langue de belle-mère", False),
        ("Plante 3", False),
    ],
)
def test_binomial_detection(nom, attendu):
    assert est_binome(nom) is attendu


def test_gaps_serve_ebauches_names_to_clarify_and_the_method(harness):
    _store, _app, client = harness
    gaps = _call(client, "get_species_gaps")
    assert [g["espece"] for g in gaps["a_documenter"]] == ["Peperomia obtusifolia"]
    assert gaps["a_documenter"][0]["plantes"] == ["Pépé"]
    assert {g["espece"] for g in gaps["noms_a_preciser"]} == {"Langue de belle-mère", "Monstera"}
    assert "Méthode de rédaction" in gaps["methode"]
    assert "extrait" in json.dumps(gaps["schema"])


def test_write_lifts_the_ebauche_at_once(harness):
    _store, app, client = harness
    result = _write(client, _fiche())
    assert result["revision_id"] > 0
    assert result["plantes_couvertes"] == ["Pépé"]
    assert [s["verification"] for s in result["sources"]] == ["verifiee", "verifiee"]
    plant = app.state.inventory.by_id["pepe"]
    assert plant.a_documenter is False and plant.exigences.froid == 12
    assert _call(client, "get_species_gaps")["a_documenter"] == []


def test_write_with_a_dead_source_is_refused_and_writes_nothing(harness):
    store, _app, client = harness
    with respx.mock(assert_all_called=False) as mock:
        mock.get(RHS).return_value = httpx.Response(200, html=PAGE)
        mock.get(UMN).return_value = httpx.Response(404)
        result = _call(client, "write_species_fiche", {"fiche": _fiche()})
    assert "404" in result["erreur"]
    assert all(f.espece != "Peperomia obtusifolia" for f in store.species_fiches())


def test_write_with_one_verified_source_breaks_the_contract(harness):
    _store, _app, client = harness
    with respx.mock(assert_all_called=False) as mock:
        mock.get(RHS).return_value = httpx.Response(200, html=PAGE)
        mock.get(UMN).return_value = httpx.Response(403)
        result = _call(client, "write_species_fiche", {"fiche": _fiche()})
    assert "verified" in result["erreur"]


def test_refusal_brings_the_ebauche_back_and_serves_the_motif_once(harness):
    _store, app, client = harness
    _write(client, _fiche())
    refus = _call(
        client, "refuse_species_fiche", {"espece": "Peperomia obtusifolia", "motif": "froid faux"}
    )
    assert refus["ebauche"] is True
    assert app.state.inventory.by_id["pepe"].a_documenter is True
    gap = _call(client, "get_species_gaps")["a_documenter"][0]
    assert gap["motifs_refus"] == ["froid faux"]
    # Second refusal: no automatic relance any more, the gap waits for Arnaud.
    _write(client, _fiche(10))
    _call(client, "refuse_species_fiche", {"espece": "Peperomia obtusifolia", "motif": "encore"})
    gaps = _call(client, "get_species_gaps")
    assert gaps["a_documenter"] == []
    assert [g["espece"] for g in gaps["sur_demande"]] == ["Peperomia obtusifolia"]


def test_refused_revision_of_a_seed_fiche_is_served_for_one_relance(harness):
    _store, app, client = harness
    fiche = {**_fiche(), "espece": "Epipremnum aureum"}
    page = PAGE.replace("Peperomia obtusifolia", "Epipremnum aureum")
    with respx.mock(assert_all_called=False) as mock:
        mock.get(RHS).return_value = httpx.Response(200, html=page)
        mock.get(UMN).return_value = httpx.Response(200, html=page)
        assert "erreur" not in _call(client, "write_species_fiche", {"fiche": fiche})
    refus = _call(client, "refuse_species_fiche", {"espece": "Epipremnum aureum", "motif": "non"})
    assert refus["ebauche"] is False and refus["fiche_courante"]["auteur"] == "amorce"
    assert app.state.inventory.by_id["pothos"].exigences.froid == 13
    reprendre = _call(client, "get_species_gaps")["a_reprendre"]
    assert reprendre == [{"espece": "Epipremnum aureum", "plantes": ["Grand Pothos"], "motifs_refus": ["non"]}]


def test_refusing_an_unknown_species_is_an_explicit_error(harness):
    _store, _app, client = harness
    assert "erreur" in _call(client, "refuse_species_fiche", {"espece": "Planta inventa", "motif": "x"})


def test_refusal_wakes_hermes_for_the_relance(harness, monkeypatch):
    from agentjardinier import hermes_wake

    calls = []
    monkeypatch.setattr(hermes_wake, "planifier", lambda s, evenement, espece, store=None: calls.append((evenement, espece)))
    _store, _app, client = harness
    _write(client, _fiche())
    _call(client, "refuse_species_fiche", {"espece": "Peperomia obtusifolia", "motif": "non"})
    assert calls == [("refus", "Peperomia obtusifolia")]
