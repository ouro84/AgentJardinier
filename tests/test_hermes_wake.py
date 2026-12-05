"""The app wakes Hermes when an Ébauche needs its fiche (ADR 0009, #65).

respx-mocked: zero network. The signature is Hermes' generic V2 scheme:
hex HMAC-SHA256 of "<timestamp>.<body>" with X-Webhook-Timestamp.
"""

import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from agentjardinier import hermes_wake
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.inventory import load_inventory
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
WEBHOOK = "http://127.0.0.1:8644/webhooks/jardinier-fiches"
SECRET = "webhook-secret-value"
HEADERS = {"Authorization": "Bearer api-token-value"}


def _env(clean_env, webhook: bool = True) -> None:
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    if webhook:
        clean_env.setenv("HERMES_WEBHOOK_URL", WEBHOOK)
        clean_env.setenv("HERMES_WEBHOOK_SECRET", SECRET)


def test_wake_posts_a_v2_signed_event(clean_env):
    _env(clean_env)
    settings = load_settings(env_file=None)
    with respx.mock() as mock:
        route = mock.post(WEBHOOK)
        route.return_value = httpx.Response(202)
        assert hermes_wake.reveiller(settings, "ebauche", "Peperomia obtusifolia") is True
    request = route.calls.last.request
    timestamp = request.headers["X-Webhook-Timestamp"]
    attendu = hmac.new(
        SECRET.encode(), timestamp.encode() + b"." + request.content, hashlib.sha256
    ).hexdigest()
    assert request.headers["X-Webhook-Signature-V2"] == attendu
    body = json.loads(request.content)
    assert body["evenement"] == "ebauche" and body["espece"] == "Peperomia obtusifolia"


def test_wake_is_off_without_url_or_secret(clean_env):
    _env(clean_env, webhook=False)
    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(WEBHOOK)
        assert hermes_wake.reveiller(load_settings(env_file=None), "ebauche", "X y") is False
    assert not route.called


@pytest.mark.parametrize("failure", [httpx.ConnectError("down"), httpx.Response(500)])
def test_wake_never_raises(clean_env, failure):
    _env(clean_env)
    with respx.mock() as mock:
        route = mock.post(WEBHOOK)
        if isinstance(failure, Exception):
            route.side_effect = failure
        else:
            route.return_value = failure
        assert hermes_wake.reveiller(load_settings(env_file=None), "ebauche", "X y") is False


# --- Where the app wakes Hermes ---


@pytest.fixture
def harness(clean_env, tmp_path, monkeypatch):
    _env(clean_env)
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        hermes_wake, "planifier", lambda settings, evenement, espece, store=None: calls.append((evenement, espece))
    )
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(
        "plants:\n  - id: zz\n    nom: Plante ZZ\n    espece: Zamioculcas zamiifolia\n"
        "    piece: climate.salon\n",
        encoding="utf-8",
    )
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_inventory(inventory_path),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        inventory_path=inventory_path,
    )
    return calls, TestClient(app)


def test_new_ebauche_wakes_hermes(harness):
    calls, client = harness
    response = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Pépé", "espece": "Peperomia obtusifolia", "piece": "climate.salon"},
    )
    assert response.status_code == 201
    assert calls == [("ebauche", "Peperomia obtusifolia")]


def test_documented_species_does_not_wake_hermes(harness):
    calls, client = harness
    client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Pothos", "espece": "Epipremnum aureum", "piece": "climate.salon"},
    )
    assert calls == []


def test_species_correction_of_an_ebauche_wakes_hermes(harness):
    calls, client = harness
    created = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Monstre", "espece": "Monstera", "piece": "climate.salon"},
    ).json()
    client.put(
        f"/inventory/plants/{created['id']}",
        headers=HEADERS,
        json={"nom": "Monstre", "espece": "Peperomia obtusifolia", "piece": "climate.salon"},
    )
    assert calls == [("ebauche", "Monstera"), ("ebauche", "Peperomia obtusifolia")]


# --- UI refusal (ADR 0009, Q3b): same effect as the MCP tool ---


def _hermes_revision(store, espece: str) -> None:
    from datetime import UTC, datetime

    source = {"extrait": "x", "consulte_le": "2026-11-30", "verification": "verifiee"}
    store.create_species_revision(
        {
            "espece": espece,
            "rang": "espece",
            "noms_communs": ["Pépéromia"],
            "synonymes": [],
            "groupe": "A",
            "lumiere": "moyen",
            "arrosage": "sec",
            "saisonnalite": "repos",
            "exigences": {},
            "sources": [
                {**source, "url": "https://www.rhs.org.uk/a"},
                {**source, "url": "https://extension.umn.edu/b", "verification": "verifiee"},
                {**source, "url": "https://www.missouribotanicalgarden.org/c", "verification": "non_verifiable"},
            ],
        },
        "hermes",
        datetime.now(UTC),
    )


def test_ui_refusal_brings_the_ebauche_back_and_wakes_hermes(harness):
    calls, client = harness
    created = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Pépé", "espece": "Peperomia obtusifolia", "piece": "climate.salon"},
    ).json()
    store = client.app.state.snapshot_store
    _hermes_revision(store, "Peperomia obtusifolia")
    from agentjardinier.enrichment import inventaire_recharge

    client.app.state.inventory = inventaire_recharge(client.app.state.inventory, store.species_fiches())
    fiche = client.get(f"/inventory/plants/{created['id']}", headers=HEADERS).json()["plante"]["fiche"]
    assert fiche["auteur"] == "hermes"
    assert [c["verification"] for c in fiche["citations"]] == ["verifiee", "verifiee", "non_verifiable"]

    response = client.post(
        "/inventory/species/refus",
        headers=HEADERS,
        json={"espece": "Peperomia obtusifolia", "motif": "arrosage faux"},
    )
    assert response.status_code == 200
    assert response.json()["ebauche"] is True
    plante = client.get(f"/inventory/plants/{created['id']}", headers=HEADERS).json()["plante"]
    assert plante["a_documenter"] is True
    assert calls[-1] == ("refus", "Peperomia obtusifolia")


def test_ui_refusal_needs_a_motif_and_a_fiche(harness):
    _calls, client = harness
    assert client.post(
        "/inventory/species/refus", headers=HEADERS, json={"espece": "Planta inventa", "motif": "x"}
    ).status_code == 404
    assert client.post(
        "/inventory/species/refus", headers=HEADERS, json={"espece": "Zamioculcas zamiifolia", "motif": " "}
    ).status_code == 422
