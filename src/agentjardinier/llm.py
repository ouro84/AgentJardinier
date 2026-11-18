"""Isolated LLM interface (issue #10, ADR 0006): the rest of the code speaks
to ONE contract (``generate``); engines change with one env line.

Locked verdict (grilling 2026-11-18, traced on the issue):

- Three required keys - OpenRouter, z.ai platform, Google AI Studio (free
  tier; NOT Google Cloud). Secrets never logged, never in the repo.
- Cascade of five links, ONE attempt each, 60 s timeout per call (starting
  point, re-evaluated on dev measurements). The chain IS the retry:
  429 / timeout / 5xx / unusable payload -> next link; exhausted chain ->
  ``LlmError`` with an explicit summary, NEVER invented text.
- Config lives in env, not in code (ADR 0006 promise): ``OPENROUTER_MODELS``
  and ``ZAI_MODELS`` are comma cascades, ``GOOGLE_MODEL`` a single id.
- Two adapters only: OpenAI-compatible (OpenRouter + z.ai share the same
  protocol) and native Gemini (AI Studio has its own format). The z.ai
  coding-plan key stays excluded (ADR 0006).
- Measured defaults (2026-11-18): OpenRouter free pool has no GLM -> the
  z.ai fallback runs on the z.ai platform directly; the only free Gemini
  access is AI Studio. z.ai free flash cascade ``glm-4.7-flash ->
  glm-4.5-flash`` (measured against docs.z.ai pricing); Google default
  ``gemini-flash-latest`` (latest alias, hot-swapped with notice - the
  anti-drift tool for a fallback link).
- The winning link is returned with the result (traced by callers and
  stored with the Conseil in #11 - M5 evaluation surface).
"""

import logging
from dataclasses import dataclass
from typing import Callable

import httpx

from agentjardinier.settings import Settings

logger = logging.getLogger(__name__)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
ZAI_BASE_URL = "https://api.z.ai/api/paas/v4"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_TIMEOUT_SECONDS = 60.0

_SYSTEM_HEADERS = {"Content-Type": "application/json"}


@dataclass(frozen=True)
class LlmResult:
    """One Conseil text and the cascade link that produced it."""

    text: str
    link: str


class LlmError(Exception):
    """Every cascade link failed; no text was produced (never invented)."""


@dataclass(frozen=True)
class _Link:
    """One cascade link: where to call, how, and how to read the answer."""

    name: str
    call: Callable[[httpx.Client, str, str], str]


def _openai_compatible_call(
    url: str, headers: dict[str, str], model: str
) -> Callable[[httpx.Client, str, str], str]:
    def call(client: httpx.Client, system: str, prompt: str) -> str:
        response = client.post(
            url,
            headers=headers,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty completion")
        return content

    return call


def _gemini_call(
    url: str, headers: dict[str, str], model: str
) -> Callable[[httpx.Client, str, str], str]:
    def call(client: httpx.Client, system: str, prompt: str) -> str:
        response = client.post(
            url,
            headers=headers,
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            },
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts)
        if not text.strip():
            raise ValueError("empty completion")
        return text

    return call


def _split_models(value: str) -> list[str]:
    models = [model.strip() for model in value.split(",") if model.strip()]
    if not models:
        raise ValueError("model cascade must contain at least one model id")
    return models


def _links(settings: Settings) -> list[_Link]:
    """Build the cascade in the arbitrated order (verdict #10)."""
    links: list[_Link] = []
    for model in _split_models(settings.openrouter_models):
        links.append(
            _Link(
                name=f"openrouter:{model}",
                call=_openai_compatible_call(
                    url=f"{OPENROUTER_BASE_URL}/chat/completions",
                    headers={
                        **_SYSTEM_HEADERS,
                        "Authorization": (
                            "Bearer "
                            f"{settings.openrouter_api_key.get_secret_value()}"
                        ),
                    },
                    model=model,
                ),
            )
        )
    for model in _split_models(settings.zai_models):
        links.append(
            _Link(
                name=f"zai:{model}",
                call=_openai_compatible_call(
                    url=f"{ZAI_BASE_URL}/chat/completions",
                    headers={
                        **_SYSTEM_HEADERS,
                        "Authorization": (
                            "Bearer " f"{settings.zai_api_key.get_secret_value()}"
                        ),
                    },
                    model=model,
                ),
            )
        )
    links.append(
        _Link(
            name=f"google:{settings.google_model}",
            call=_gemini_call(
                url=(
                    f"{GEMINI_BASE_URL}/models/{settings.google_model}"
                    ":generateContent"
                ),
                headers={
                    **_SYSTEM_HEADERS,
                    "x-goog-api-key": settings.google_api_key.get_secret_value(),
                },
                model=settings.google_model,
            ),
        )
    )
    return links


def _log_failure(link_name: str, kind: str, detail: str) -> None:
    # Differentiated failure kinds (verdict #10): config / quota / transitoire.
    # Never any credential material here - link name and status or exception
    # class only.
    logger.warning("LLM link %s failed (%s): %s", link_name, kind, detail)


def generate(
    system: str,
    prompt: str,
    settings: Settings,
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
) -> LlmResult:
    """Run the prompt through the cascade; return text + winning link.

    The ``transport`` parameter exists for tests (mock HTTP, zero network);
    production passes nothing.
    """
    failures: list[str] = []
    with httpx.Client(timeout=timeout, transport=transport) as client:
        for link in _links(settings):
            try:
                text = link.call(client, system, prompt)
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                kind = (
                    "quota"
                    if status == 429
                    else "config"
                    if status in (401, 403)
                    else "transitoire"
                )
                _log_failure(link.name, kind, f"HTTP {status}")
                failures.append(f"{link.name}: HTTP {status}")
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                _log_failure(link.name, "transitoire", type(exc).__name__)
                failures.append(f"{link.name}: {type(exc).__name__}")
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                _log_failure(link.name, "unusable payload", type(exc).__name__)
                failures.append(f"{link.name}: unusable payload")
            else:
                logger.info("LLM link %s served the request", link.name)
                return LlmResult(text=text, link=link.name)
    raise LlmError(
        "All LLM links failed; no text was produced - " + "; ".join(failures)
    )
