"""POST /declarations: bearer-protected, free type, no deletion (issue #8).

Zero network; the store is a real SQLite store on tmp_path (issue #7).
Canonical resolution of the plant label against the inventory (issue #9).
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings

HEADERS = {"Authorization": "Bearer api-token-value"}


@pytest.fixture
def harness(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    app = create_app(settings, RuntimeStatus(), None, store)
    return store, TestClient(app)


@pytest.fixture
def inventory_harness(clean_env, tmp_path):
    """Harness with a small loaded inventory (canonical resolution, #9)."""
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    inventory = Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(
                    froid=13, chaud=30, air_sec=40, air_humide=60
                ),
                lumiere="moyen",
                groupe="A",
                arrosage="sec sur 2-3 cm",
                saisonnalite="repos hivernal",
            ),
            Plant(
                id="plante_bastien",
                nom="plante Bastien",
                espece="Phlebodium aureum",
                piece="climate.salon",
                exigences=PlantRequirements(froid=12, air_sec=40),
                lumiere="tamisé",
                groupe="B",
                arrosage="frais, jamais détrempé",
                saisonnalite="réduit en hiver",
            ),
        ]
    )
    app = create_app(settings, RuntimeStatus(), None, store, None, inventory)
    return store, TestClient(app)


def test_requires_bearer(harness):
    _store, client = harness
    assert client.post("/declarations", json={}).status_code == 401
    assert (
        client.post(
            "/declarations", json={}, headers={"Authorization": "Bearer wrong"}
        ).status_code
        == 401
    )


def test_creation_returns_201_and_persists(harness):
    store, client = harness
    response = client.post(
        "/declarations",
        json={"plante": "pothos", "type": "arrosage", "note": "Généreuse"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["id"] >= 1
    assert body["plante"] == "pothos"
    assert body["type"] == "arrosage"
    assert body["note"] == "Généreuse"
    assert body["date_declaree"]  # defaulted to now
    with store._engine.connect() as connection:
        row = connection.execute(
            sa.text(
                "SELECT plante, type, note, recu_le FROM declarations WHERE id = :id"
            ),
            {"id": body["id"]},
        ).one()
    assert row[0] == "pothos"
    assert row[1] == "arrosage"
    assert row[2] == "Généreuse"
    assert row[3]  # server receipt time filled


def test_explicit_date_is_honored(harness):
    _store, client = harness
    declared = "2026-01-14T08:30:00+00:00"
    response = client.post(
        "/declarations",
        json={"plante": "ficus", "type": "rempotage", "date": declared},
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["date_declaree"] == declared


def test_date_defaults_to_now(harness):
    _store, client = harness
    before = datetime.now(UTC)
    response = client.post(
        "/declarations", json={"plante": "fougère", "type": "engrais"}, headers=HEADERS
    )
    after = datetime.now(UTC)
    assert response.status_code == 201
    returned = datetime.fromisoformat(response.json()["date_declaree"])
    assert before <= returned.replace(tzinfo=UTC) <= after


def test_iso_date_with_z_suffix_is_accepted(harness):
    _store, client = harness
    response = client.post(
        "/declarations",
        json={"plante": "kentia", "type": "taille", "date": "2026-01-14T08:30:00Z"},
        headers=HEADERS,
    )
    assert response.status_code == 201


def test_invalid_date_is_422(harness):
    _store, client = harness
    response = client.post(
        "/declarations",
        json={"plante": "pothos", "type": "arrosage", "date": "hier matin"},
        headers=HEADERS,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("field", ["plante", "type"])
def test_empty_required_fields_are_422(harness, field):
    _store, client = harness
    payload = {"plante": "pothos", "type": "arrosage"}
    payload[field] = "   "
    response = client.post("/declarations", json=payload, headers=HEADERS)
    assert response.status_code == 422


def test_type_is_free_in_schema(harness):
    _store, client = harness
    for declaration_type in ("bouturage", "engrais", "type_nouveau_pas_documente"):
        response = client.post(
            "/declarations",
            json={"plante": "pilea", "type": declaration_type},
            headers=HEADERS,
        )
        assert response.status_code == 201


def test_no_deletion_route_exists(harness):
    _store, client = harness
    # No DELETE route exists (PRD F3: history is a truth). Since the MCP
    # catch-all transport (#12) was mounted last, unmatched method/path
    # combinations land there and answer 404 - the absence of a deletion
    # route holds, and is proven even more directly than by a 405.
    assert client.delete("/declarations/1", headers=HEADERS).status_code == 404
    assert client.delete("/declarations", headers=HEADERS).status_code == 404


# --- canonical resolution (issue #9) -----------------------------------------


def test_exact_case_insensitive_match_canonicalizes_the_label(inventory_harness):
    store, client = inventory_harness
    response = client.post(
        "/declarations",
        json={"plante": "  GRAND POTHOS ", "type": "arrosage"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["plante"] == "Grand Pothos"
    with store._engine.connect() as connection:
        row = connection.execute(
            sa.text("SELECT plante FROM declarations WHERE id = :id"),
            {"id": response.json()["id"]},
        ).one()
    assert row[0] == "Grand Pothos"


def test_unknown_plant_is_stored_as_declared(inventory_harness):
    _store, client = inventory_harness
    response = client.post(
        "/declarations",
        json={"plante": "le ficus du salon", "type": "arrosage"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["plante"] == "le ficus du salon"


def test_partial_or_article_match_does_not_canonicalize(inventory_harness):
    _store, client = inventory_harness
    for label in ("le pothos", "Grand Pothos du salon"):
        response = client.post(
            "/declarations", json={"plante": label, "type": "arrosage"}, headers=HEADERS
        )
        assert response.status_code == 201
        assert response.json()["plante"] == label


def test_declaring_by_plant_id_canonicalizes_to_nom(inventory_harness):
    """The UI posts the plant id (slug); it must resolve to the nom so the
    declaration is found again by the readers (fiche, Boucle, calendar)."""
    store, client = inventory_harness
    response = client.post(
        "/declarations",
        json={"plante": "plante_bastien", "type": "arrosage"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["plante"] == "plante Bastien"
    assert "arrosage" in store.last_declaration_per_type("plante Bastien")
