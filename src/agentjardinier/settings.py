"""Application settings: strict, fail-fast, never logged.

Locked M1 decisions (issue #4, grilling 2026-11-17):

- ``HA_BASE_URL``, ``HA_TOKEN``, ``API_BEARER_TOKEN`` are required; the app
  refuses to start with one clear message per problem.
- ``POLL_INTERVAL_MINUTES`` is optional, default 60, validated within
  [15, 60] (ADR 0005).
- ``RETENTION_DAYS`` is optional, default 365 (rolling snapshot retention,
  arbitrages 4/5 on issues #7/#4).
"""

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
}


class Settings(BaseSettings):
    """Environment-driven settings; secrets are ``SecretStr`` (never logged)."""

    ha_base_url: str
    ha_token: SecretStr
    api_bearer_token: SecretStr
    poll_interval_minutes: int = Field(default=60)
    retention_days: int = Field(default=365)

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
