"""LLM cascade: isolated interface, failover, explicit errors (issue #10).

Zero network: ``httpx.MockTransport`` serves fixture-shaped responses
(structure of the real APIs, synthetic values - SPEC fixture protocol).
The cascade order is the arbitrated one: OpenRouter (2) -> z.ai (2) ->
Google AI Studio (1); one attempt per link; the winning link is traced.
"""

import json
from pathlib import Path

import httpx
import pytest

from agentjardinier.llm import DEFAULT_TIMEOUT_SECONDS, LlmError, generate
from agentjardinier.settings import Settings

FIXTURES = Path(__file__).resolve().parent / "fixtures"

SYSTEM = "Tu formules, tu ne calcules pas."
PROMPT = "Rédige le Conseil de test."


def _settings(**overrides) -> Settings:
    values: dict = {
        "ha_base_url": "http://192.0.2.10:8123",
        "ha_token": "ha-token",
        "api_bearer_token": "api-token",
        "openrouter_api_key": "test-openrouter-key",
        "zai_api_key": "test-zai-key",
        "google_api_key": "test-google-key",
    }
    values.update(overrides)
    return Settings(**values)


def _fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _fixture_text(name: str) -> str:
    return json.loads(_fixture_bytes(name).decode("utf-8"))


class _Router:
    """Per-host scripted responses: status codes, payloads, or exceptions."""

    def __init__(self) -> None:
        self.scripts: dict[str, list] = {}
        self.calls: dict[str, list[httpx.Request]] = {}

    def script(self, host: str, *steps) -> None:
        self.scripts[host] = list(steps)

    def transport(self) -> httpx.MockTransport:
        router = self

        def handler(request: httpx.Request) -> httpx.Response:
            router.calls.setdefault(request.url.host, []).append(request)
            steps = router.scripts.get(request.url.host)
            if not steps:
                raise AssertionError(f"unexpected host {request.url.host}")
            step = steps.pop(0) if len(steps) > 1 else steps[0]
            if isinstance(step, Exception):
                raise step
            if isinstance(step, int):
                return httpx.Response(status_code=step)
            return httpx.Response(status_code=200, content=step)

        return httpx.MockTransport(handler)

    def call_count(self, host: str) -> int:
        return len(self.calls.get(host, []))


def test_first_link_serves_and_is_traced():
    router = _Router()
    router.script(
        "openrouter.ai",
        _fixture_bytes("llm_openrouter_success.json"),
    )
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "openrouter:google/gemma-4-31b-it:free"
    assert "Conseil de test (fixture)" in result.text
    assert router.call_count("openrouter.ai") == 1
    # Later links untouched: the chain stops at the first success.
    assert router.call_count("api.z.ai") == 0
    assert router.call_count("generativelanguage.googleapis.com") == 0


def test_request_carries_model_and_bearer():
    router = _Router()
    router.script(
        "openrouter.ai",
        _fixture_bytes("llm_openrouter_success.json"),
    )
    generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    request = router.calls["openrouter.ai"][0]
    assert request.headers["Authorization"] == "Bearer test-openrouter-key"
    body = json.loads(request.content)
    assert body["model"] == "google/gemma-4-31b-it:free"
    assert body["messages"][0] == {"role": "system", "content": SYSTEM}
    assert body["messages"][1] == {"role": "user", "content": PROMPT}


def test_quota_on_both_openrouter_links_falls_through_to_zai():
    router = _Router()
    router.script("openrouter.ai", 429, 429)  # both models rate-limited
    router.script("api.z.ai", _fixture_bytes("llm_zai_success.json"))
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "zai:glm-4.7-flash"
    assert router.call_count("openrouter.ai") == 2  # one attempt per link
    assert router.call_count("api.z.ai") == 1


def test_timeout_falls_through_to_the_next_link():
    router = _Router()
    router.script("openrouter.ai", httpx.ConnectTimeout("too slow"))
    router.script("api.z.ai", _fixture_bytes("llm_zai_success.json"))
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "zai:glm-4.7-flash"


def test_server_error_falls_through_to_the_next_link():
    router = _Router()
    router.script("openrouter.ai", 500)
    router.script("api.z.ai", _fixture_bytes("llm_zai_success.json"))
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "zai:glm-4.7-flash"


def test_unusable_payload_falls_through_to_the_next_link():
    router = _Router()
    router.script(
        "openrouter.ai",
        json.dumps({"choices": []}).encode("utf-8"),  # structurally valid, unusable
    )
    router.script("api.z.ai", _fixture_bytes("llm_zai_success.json"))
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "zai:glm-4.7-flash"


def test_gemma_on_the_google_key_is_tried_before_gemini_flash():
    router = _Router()
    router.script("openrouter.ai", 429, 429)
    router.script("api.z.ai", 429, 429)
    router.script("generativelanguage.googleapis.com", 503, _fixture_bytes("llm_gemini_success.json"))
    result = generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    assert result.link == "google:gemini-flash-latest"
    assert result.trace.echecs[-1].startswith("google:gemma-4-31b-it")
    urls = [str(call.url) for call in router.calls["generativelanguage.googleapis.com"]]
    assert "gemma-4-31b-it:generateContent" in urls[0]
    assert "gemini-flash-latest:generateContent" in urls[1]


def test_google_link_is_the_last_resort_and_parses_gemini_shape():
    router = _Router()
    router.script("openrouter.ai", 429, 429)
    router.script("api.z.ai", 429, 429)
    router.script(
        "generativelanguage.googleapis.com",
        _fixture_bytes("llm_gemini_success.json"),
    )
    result = generate(
        SYSTEM, PROMPT, _settings(google_model="gemini-flash-latest"), transport=router.transport()
    )
    assert result.link == "google:gemini-flash-latest"
    assert "Conseil de test (fixture Google)" in result.text
    request = router.calls["generativelanguage.googleapis.com"][0]
    assert request.headers["x-goog-api-key"] == "test-google-key"
    body = json.loads(request.content)
    assert "systemInstruction" in body
    assert body["contents"][0]["parts"][0]["text"] == PROMPT


def test_exhausted_chain_raises_an_explicit_error_without_leaking_secrets():
    router = _Router()
    router.script("openrouter.ai", 429, 429)
    router.script("api.z.ai", 500, httpx.ConnectTimeout("down"))
    router.script("generativelanguage.googleapis.com", 403)
    with pytest.raises(LlmError) as excinfo:
        generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    message = str(excinfo.value)
    # Explicit summary of every link, no invented text, no secret material.
    assert "openrouter:google/gemma-4-31b-it:free" in message
    assert "zai:glm-4.5-flash" in message
    assert "google:gemma-4-31b-it" in message
    assert "google:gemini-flash-latest" in message
    assert "no text was produced" in message
    assert "test-openrouter-key" not in message
    assert "test-zai-key" not in message
    assert "test-google-key" not in message


def test_model_overrides_reorder_the_cascade():
    settings = _settings(
        openrouter_models="nvidia/nemotron-3-ultra-550b-a55b:free",
    )
    router = _Router()
    router.script(
        "openrouter.ai",
        _fixture_bytes("llm_openrouter_success.json"),
    )
    result = generate(SYSTEM, PROMPT, settings, transport=router.transport())
    assert result.link == "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free"
    body = json.loads(router.calls["openrouter.ai"][0].content)
    assert body["model"] == "nvidia/nemotron-3-ultra-550b-a55b:free"


def test_default_timeout_is_the_arbitrated_starting_point():
    assert DEFAULT_TIMEOUT_SECONDS == 60.0


# --- Trace of every call (ADR 0011, issue #23) ------------------------------


def test_success_trace_carries_tokens_and_no_failure():
    router = _Router()
    router.script("openrouter.ai", _fixture_bytes("llm_openrouter_success.json"))
    trace = generate(SYSTEM, PROMPT, _settings(), transport=router.transport()).trace
    assert trace.maillon == "openrouter:google/gemma-4-31b-it:free"
    assert trace.echecs == ()
    assert (trace.tokens_entree, trace.tokens_sortie) == (120, 40)
    assert trace.duree_ms >= 0


def test_fallback_trace_lists_the_fallen_links_and_gemini_tokens():
    router = _Router()
    router.script("openrouter.ai", 429, 429)
    router.script("api.z.ai", 500, httpx.ConnectTimeout("down"))
    router.script(
        "generativelanguage.googleapis.com", 503, _fixture_bytes("llm_gemini_success.json")
    )
    trace = generate(SYSTEM, PROMPT, _settings(), transport=router.transport()).trace
    assert trace.maillon == "google:gemini-flash-latest"
    assert trace.echecs == (
        "openrouter:google/gemma-4-31b-it:free: HTTP 429",
        "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free: HTTP 429",
        "zai:glm-4.7-flash: HTTP 500",
        "zai:glm-4.5-flash: ConnectTimeout",
        "google:gemma-4-31b-it: HTTP 503",
    )
    assert (trace.tokens_entree, trace.tokens_sortie) == (121, 38)


def test_missing_usage_leaves_tokens_unknown():
    router = _Router()
    payload = json.loads(_fixture_bytes("llm_openrouter_success.json"))
    del payload["usage"]
    router.script("openrouter.ai", json.dumps(payload).encode())
    trace = generate(SYSTEM, PROMPT, _settings(), transport=router.transport()).trace
    assert (trace.tokens_entree, trace.tokens_sortie) == (None, None)


def test_exhausted_chain_error_carries_its_trace():
    router = _Router()
    router.script("openrouter.ai", 429, 429)
    router.script("api.z.ai", 429, 429)
    router.script("generativelanguage.googleapis.com", 503)
    with pytest.raises(LlmError) as excinfo:
        generate(SYSTEM, PROMPT, _settings(), transport=router.transport())
    trace = excinfo.value.trace
    assert trace.maillon is None
    assert len(trace.echecs) == 6
    assert trace.echecs[-1] == "google:gemini-flash-latest: HTTP 503"
    assert all("test-" not in echec for echec in trace.echecs)
