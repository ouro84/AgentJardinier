"""Application settings: strict, fail-fast, never logged.

Locked M1 decisions (issue #4, grilling 2026-11-17):

- ``HA_BASE_URL``, ``HA_TOKEN``, ``API_BEARER_TOKEN`` are required; the app
  refuses to start with one clear message per problem.
- ``POLL_INTERVAL_MINUTES`` is optional, default 60, validated within
  [15, 60] (ADR 0005).
- ``RETENTION_DAYS`` is optional, default 365 (rolling snapshot retention,
  arbitrages 4/5 on issues #7/#4).

Locked M2a decisions (issue #10, grilling 2026-11-18):

- ``OPENROUTER_API_KEY``, ``ZAI_API_KEY``, ``GOOGLE_API_KEY`` are required
  (three independent providers; the explicit Arnaud decision that amended
  the M1 "5 keys" lock). ``ZAI_API_KEY`` is the z.ai platform key - the
  coding-plan key stays excluded (ADR 0006).
- ``OPENROUTER_MODELS``, ``ZAI_MODELS``, ``GOOGLE_MODEL`` are optional with
  arbitrated defaults: the engine changes with one env line (ADR 0006).

M3 decisions (grilling 2026-11-20):

- ``STATIC_DIR`` is optional: when set to an existing directory, the app
  serves the Next.js static export from it (ADR 0003). Unset in dev: the
  UI runs under ``next dev`` and only calls the API.
- ``UI_DEV_ORIGIN`` is optional: when set (e.g. http://localhost:3000),
  CORS allows that one origin so the dev UI reaches this API. Empty in
  production: same-origin only, no CORS surface at all.
- No UI secret: the E1 PIN IS ``API_BEARER_TOKEN`` (issue #18, one secret
  total). The UI verifies it against an authenticated endpoint.

M4 decision (issue #21 PR B, probe of 2026-11-29):

- ``VISION_MODELS`` is optional: a dedicated ``provider:model`` cascade for
  the photo prefill (providers: google, openrouter, zai), separate from the
  Conseil cascade. Default = the links the probe saw answer right.

M5 decision (issue #22, ADR 0010):

- ``EVALUATION_START`` is optional: the date (YYYY-MM-DD) the Période
  d'évaluation starts. Absent: the period has not started, the stats say so.
  Not a secret; it lives in the host ``.env`` like the other settings.
"""

from datetime import date
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Field name -> environment key, for actionable boot error messages.
_ENV_KEYS = {
    "ha_base_url": "HA_BASE_URL",
    "ha_token": "HA_TOKEN",
    "api_bearer_token": "API_BEARER_TOKEN",
    "poll_interval_minutes": "POLL_INTERVAL_MINUTES",
    "retention_days": "RETENTION_DAYS",
    "openrouter_api_key": "OPENROUTER_API_KEY",
    "zai_api_key": "ZAI_API_KEY",
    "google_api_key": "GOOGLE_API_KEY",
    "openrouter_models": "OPENROUTER_MODELS",
    "zai_models": "ZAI_MODELS",
    "google_model": "GOOGLE_MODEL",
    "vision_models": "VISION_MODELS",
    "static_dir": "STATIC_DIR",
    "ui_dev_origin": "UI_DEV_ORIGIN",
    "evaluation_start": "EVALUATION_START",
}


class Settings(BaseSettings):
    """Environment-driven settings; secrets are ``SecretStr`` (never logged)."""

    ha_base_url: str
    ha_token: SecretStr
    api_bearer_token: SecretStr
    poll_interval_minutes: int = Field(default=60)
    retention_days: int = Field(default=365)
    openrouter_api_key: SecretStr
    zai_api_key: SecretStr
    google_api_key: SecretStr
    openrouter_models: str = (
        "google/gemma-4-31b-it:free,nvidia/nemotron-3-ultra-550b-a55b:free"
    )
    zai_models: str = "glm-4.7-flash,glm-4.5-flash"
    google_model: str = "gemini-flash-latest"
    vision_models: str = (
        "google:gemini-flash-lite-latest,"
        "openrouter:nvidia/nemotron-3.5-super-vl:free,"
        "openrouter:google/gemma-4-31b-it:free"
    )
    static_dir: Path | None = None
    # Host network on the KNAS (#65): the container binds the published port
    # itself; 8000 stays the default for local runs.
    listen_port: int = Field(default=8000)
    # ADR 0009: optional wake-up of Hermes (webhook route + HMAC secret);
    # absent, the daily Hermes job alone documents the Ébauches.
    hermes_webhook_url: str | None = None
    hermes_webhook_secret: SecretStr | None = None
    ui_dev_origin: str | None = None
    evaluation_start: date | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("ha_base_url")
    @classmethod
    def _validate_base_url(cls, value: str) -> str:
        # Documented KNAS pitfall: a trailing slash produces "//api/" -> 404.
        normalized = value.strip().rstrip("/")
        if not normalized.startswith(("http://", "https://")):
            raise ValueError("HA_BASE_URL must start with http:// or https://")
        return normalized

    @field_validator("poll_interval_minutes")
    @classmethod
    def _validate_poll_interval(cls, value: int) -> int:
        if not 15 <= value <= 60:
            raise ValueError("POLL_INTERVAL_MINUTES must be within [15, 60] (ADR 0005)")
        return value

    @field_validator("retention_days")
    @classmethod
    def _validate_retention_days(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("RETENTION_DAYS must be a positive integer (days)")
        return value

    @field_validator("openrouter_models", "zai_models")
    @classmethod
    def _validate_model_cascade(cls, value: str) -> str:
        models = [model.strip() for model in value.split(",") if model.strip()]
        if not models:
            raise ValueError("model cascade must contain at least one model id")
        return ",".join(models)

    @field_validator("vision_models")
    @classmethod
    def _validate_vision_models(cls, value: str) -> str:
        links = [link.strip() for link in value.split(",") if link.strip()]
        if not links:
            raise ValueError("VISION_MODELS must contain at least one provider:model link")
        for link in links:
            provider, _, model = link.partition(":")
            if provider not in ("google", "openrouter", "zai") or not model:
                raise ValueError(
                    f"VISION_MODELS link {link!r} must be provider:model with provider"
                    " in google, openrouter, zai"
                )
        return ",".join(links)

    @field_validator("google_model")
    @classmethod
    def _validate_google_model(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("GOOGLE_MODEL must be a non-empty model id")
        return stripped


def load_settings(env_file: str | Path | None = ".env") -> Settings:
    """Load settings; exit with one actionable line per problem.

    Fails fast and loud, in the same spirit as the locked HA_* settings.
    Never includes a secret value in the message.
    """
    try:
        return Settings(_env_file=env_file)
    except ValidationError as exc:
        lines = ["Invalid settings, refusing to start:"]
        for error in exc.errors():
            field = ".".join(str(part) for part in error["loc"])
            env_key = _ENV_KEYS.get(field, field)
            lines.append(f"  - {env_key}: {error['msg']}")
        lines.append("See .env.example for the expected keys and their meaning.")
        raise SystemExit("\n".join(lines)) from exc
