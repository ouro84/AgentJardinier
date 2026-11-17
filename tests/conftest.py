"""Shared fixtures: isolated environment (no network, no local .env)."""

import pytest


@pytest.fixture
def clean_env(monkeypatch):
    """Remove every settings key from the environment for the current test."""
    for key in (
        "HA_BASE_URL",
        "HA_TOKEN",
        "API_BEARER_TOKEN",
        "POLL_INTERVAL_MINUTES",
        "RETENTION_DAYS",
    ):
        monkeypatch.delenv(key, raising=False)
    return monkeypatch
