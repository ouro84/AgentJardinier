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
    "OPENROUTER_API_KEY": "test-openrouter-key",
    "ZAI_API_KEY": "test-zai-key",
    "GOOGLE_API_KEY": "test-google-key",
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


# --- LLM keys and model config (issue #10) -----------------------------------


def test_llm_model_defaults_are_the_arbitrated_cascade(clean_env):
    settings = _load(clean_env, {})
    assert settings.openrouter_models == (
        "google/gemma-4-31b-it:free,nvidia/nemotron-3-ultra-550b-a55b:free"
    )
    assert settings.zai_models == "glm-4.7-flash,glm-4.5-flash"
    assert settings.google_model == "gemma-4-31b-it,gemini-flash-latest"


def test_missing_llm_key_is_reported(clean_env):
    clean_env.setenv("HA_BASE_URL", VALID_ENV["HA_BASE_URL"])
    clean_env.setenv("HA_TOKEN", VALID_ENV["HA_TOKEN"])
    clean_env.setenv("API_BEARER_TOKEN", VALID_ENV["API_BEARER_TOKEN"])
    clean_env.setenv("OPENROUTER_API_KEY", VALID_ENV["OPENROUTER_API_KEY"])
    clean_env.setenv("GOOGLE_API_KEY", VALID_ENV["GOOGLE_API_KEY"])
    # ZAI_API_KEY volontairement absent.
    with pytest.raises(SystemExit) as excinfo:
        load_settings(env_file=None)
    assert "ZAI_API_KEY" in str(excinfo.value)


def test_empty_model_cascade_is_rejected(clean_env):
    with pytest.raises(SystemExit):
        _load(clean_env, {"OPENROUTER_MODELS": " , ,"})


def test_model_cascade_is_trimmed(clean_env):
    settings = _load(clean_env, {"ZAI_MODELS": " glm-4.7-flash , glm-4.5-flash "})
    assert settings.zai_models == "glm-4.7-flash,glm-4.5-flash"


def test_google_model_cascade_is_trimmed(clean_env):
    settings = _load(clean_env, {"GOOGLE_MODEL": " gemma-4-31b-it , gemini-flash-latest "})
    assert settings.google_model == "gemma-4-31b-it,gemini-flash-latest"


def test_empty_google_model_is_rejected(clean_env):
    with pytest.raises(SystemExit):
        _load(clean_env, {"GOOGLE_MODEL": "  "})


def test_llm_secrets_are_never_exposed_by_repr(clean_env):
    settings = _load(clean_env, {})
    rendered = f"{settings!r} {str(settings)}"
    assert "test-openrouter-key" not in rendered
    assert "test-zai-key" not in rendered
    assert "test-google-key" not in rendered


def test_listen_port_defaults_to_8000_and_follows_the_env(clean_env):
    # Host network on the KNAS (#65): the container listens on 8125 itself.
    assert _load(clean_env, {}).listen_port == 8000
    assert _load(clean_env, {"LISTEN_PORT": "8125"}).listen_port == 8125


def test_evaluation_start_is_an_optional_date(clean_env):
    from datetime import date

    assert _load(clean_env, {}).evaluation_start is None
    assert _load(clean_env, {"EVALUATION_START": "2026-12-07"}).evaluation_start == date(2026, 12, 7)
    with pytest.raises(SystemExit):
        _load(clean_env, {"EVALUATION_START": "lundi"})
