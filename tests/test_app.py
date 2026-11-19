"""App surfaces: /health open, /states bearer + 503 before first snapshot.

Zero network (issue #4); the full /states behavior ships with #6.
"""

import pytest
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.runtime import CycleState, RuntimeStatus
from agentjardinier.settings import load_settings


@pytest.fixture
def client(clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    runtime = RuntimeStatus()
    app = create_app(settings, runtime)
    return TestClient(app), runtime


def test_health_is_open_and_healthy(client):
    http, _runtime = client
    response = http.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["last_cycle"]["state"] == "never"
    assert body["last_cycle"]["at"] is None
    assert body["database"] == "unknown"
    assert body["thresholds"] == "unknown"
    assert body["inventory"] == "unknown"
    assert body["calendar"] == "unknown"


def test_health_never_leaks_secrets(client):
    http, _runtime = client
    text = http.get("/health").text
    assert "ha-token-value" not in text
    assert "api-token-value" not in text
    assert "192.0.2.10" not in text


def test_health_reflects_last_cycle(client):
    http, runtime = client
    runtime.record_cycle(CycleState.OK)
    body = http.get("/health").json()
    assert body["last_cycle"]["state"] == "ok"
    assert body["last_cycle"]["at"] is not None


def test_states_requires_bearer(client):
    http, _runtime = client
    assert http.get("/states").status_code == 401
    assert (
        http.get("/states", headers={"Authorization": "Bearer wrong"}).status_code == 401
    )
    assert http.get("/states", headers={"Authorization": "Basic abc"}).status_code == 401


def test_states_is_503_before_first_snapshot(client):
    http, _runtime = client
    response = http.get(
        "/states", headers={"Authorization": "Bearer api-token-value"}
    )
    assert response.status_code == 503
    assert "snapshot" in response.json()["detail"]
