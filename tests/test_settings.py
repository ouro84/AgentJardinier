"""Settings: strict fail-fast boot (issue #4).

Zero network; values come from the test environment (monkeypatch), never
from the local ``.env`` (``_env_file=None`` everywhere).
"""

import pytest
from pydantic import ValidationError

from agentjardinier.settings import Settings, load_settings

VALID_ENV = {
    "HA_BASE_URL": "http://192.0.2.10:8123",  # TEST-NET, valeur de documentation
    "HA_TOKEN": "ha-token-value",
    "API_BEARER_TOKEN": "api-token-value",
}

# The `clean_env` fixture (isolated environment) lives in tests/conftest.py.


def _load(clean_env, extra):
    for key, value in {**VALID_ENV, **extra}.items():
        clean_env.setenv(key, value)
    return load_settings(env_file=None)


def test_defaults_are_locked_values(clean_env):
    settings = _load(clean_env, {})
    assert settings.poll_interval_minutes == 60
    assert settings.retention_days == 365


def test_base_url_trailing_slash_is_normalized(clean_env):
    settings = _load(clean_env, {"HA_BASE_URL": "http://192.0.2.10:8123/"})
    assert settings.ha_base_url == "http://192.0.2.10:8123"


def test_missing_required_key_fails_with_clear_message(clean_env):
    clean_env.setenv("HA_BASE_URL", VALID_ENV["HA_BASE_URL"])
    clean_env.setenv("HA_TOKEN", VALID_ENV["HA_TOKEN"])
    # API_BEARER_TOKEN volontairement absent.
    with pytest.raises(SystemExit) as excinfo:
        load_settings(env_file=None)
    message = str(excinfo.value)
    assert "API_BEARER_TOKEN" in message
    assert "Invalid settings, refusing to start" in message


def test_each_missing_required_key_is_reported(clean_env):
    for missing in ("HA_BASE_URL", "HA_TOKEN", "API_BEARER_TOKEN"):
        # Reset every key each round: setenv from a previous iteration must
        # not leak into this one.
        for key in VALID_ENV:
            if key == missing:
                clean_env.delenv(key, raising=False)
            else:
                clean_env.setenv(key, VALID_ENV[key])
        with pytest.raises(SystemExit) as excinfo:
            load_settings(env_file=None)
        assert missing in str(excinfo.value)


def test_poll_interval_outside_range_is_rejected(clean_env):
    for bad in ("10", "90"):
        with pytest.raises(SystemExit):
            _load(clean_env, {"POLL_INTERVAL_MINUTES": bad})


def test_poll_interval_boundaries_are_accepted(clean_env):
    assert _load(clean_env, {"POLL_INTERVAL_MINUTES": "15"}).poll_interval_minutes == 15
    assert _load(clean_env, {"POLL_INTERVAL_MINUTES": "60"}).poll_interval_minutes == 60


def test_retention_days_must_be_positive(clean_env):
    with pytest.raises(SystemExit):
        _load(clean_env, {"RETENTION_DAYS": "0"})


def test_base_url_scheme_is_validated(clean_env):
    with pytest.raises(SystemExit):
        _load(clean_env, {"HA_BASE_URL": "ftp://192.0.2.10:8123"})


def test_secrets_are_never_exposed_by_repr(clean_env):
    settings = _load(clean_env, {})
    rendered = f"{settings!r} {str(settings)}"
    assert "ha-token-value" not in rendered
    assert "api-token-value" not in rendered


def test_strict_construction_requires_keys():
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
