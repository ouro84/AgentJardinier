"""Vision cascade for the photo prefill (issue #21 PR B, ADR 0006).

Zero network: httpx.MockTransport answers in the real API shapes (Gemini
generateContent, OpenAI-compatible chat completions), synthetic values.
Links and order measured by scripts/probe_vision.py on 2026-11-29.
"""

import base64
import json

import httpx
import pytest
from pydantic import ValidationError

from agentjardinier.llm import LlmError, analyze_photo
from agentjardinier.settings import Settings

IMAGE = b"\xff\xd8\xff\xe0synthetic-jpeg"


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


def _candidats_json(*especes: str) -> str:
    return json.dumps(
        {"candidats": [{"espece": e, "nom_courant": "Nom", "confiance": 0.9} for e in especes]}
    )


def _gemini(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}], "role": "model"}}]}


def _openai(text: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def _transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def test_default_vision_cascade_is_the_measured_one():
    assert _settings().vision_models == (
        "google:gemini-flash-lite-latest,"
        "openrouter:nvidia/nemotron-3.5-super-vl:free,"
        "openrouter:google/gemma-4-31b-it:free,"
        "google:gemma-4-31b-it"
    )


def test_vision_models_rejects_an_unknown_provider():
    with pytest.raises(ValidationError):
        _settings(vision_models="acme:model-x")


def test_first_link_answers_with_candidates_and_carries_the_image():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_gemini(_candidats_json("Epipremnum aureum", "Philodendron hederaceum")))

    result = analyze_photo(IMAGE, "image/jpeg", _settings(), transport=_transport(handler))
    assert result.link == "google:gemini-flash-lite-latest"
    assert [c.espece for c in result.candidats] == ["Epipremnum aureum", "Philodendron hederaceum"]
    body = json.loads(seen[0].content)
    inline = body["contents"][0]["parts"][1]["inline_data"]
    assert inline["mime_type"] == "image/jpeg"
    assert base64.b64decode(inline["data"]) == IMAGE
    assert seen[0].headers["x-goog-api-key"] == "test-google-key"


def test_fenced_json_and_more_than_three_candidates_are_tamed():
    text = "```json\n" + _candidats_json("A a", "B b", "C c", "D d") + "\n```"

    result = analyze_photo(
        IMAGE, "image/jpeg", _settings(), transport=_transport(lambda r: httpx.Response(200, json=_gemini(text)))
    )
    assert [c.espece for c in result.candidats] == ["A a", "B b", "C c"]


def test_confidence_is_clamped_and_bad_entries_dropped():
    text = json.dumps(
        {"candidats": [{"espece": "Ficus lyrata", "confiance": 7}, {"nom_courant": "sans espèce"}, "x"]}
    )
    result = analyze_photo(
        IMAGE, "image/jpeg", _settings(), transport=_transport(lambda r: httpx.Response(200, json=_gemini(text)))
    )
    assert len(result.candidats) == 1
    assert result.candidats[0].confiance == 1.0
    assert result.candidats[0].nom_courant is None


def test_not_a_plant_is_an_empty_answer_not_an_error():
    result = analyze_photo(
        IMAGE,
        "image/jpeg",
        _settings(),
        transport=_transport(lambda r: httpx.Response(200, json=_gemini('{"candidats": []}'))),
    )
    assert result.candidats == []


def test_overloaded_link_falls_through_to_openrouter_with_a_data_url():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "generativelanguage.googleapis.com":
            return httpx.Response(503)
        return httpx.Response(200, json=_openai(_candidats_json("Zamioculcas zamiifolia")))

    result = analyze_photo(IMAGE, "image/png", _settings(), transport=_transport(handler))
    assert result.link == "openrouter:nvidia/nemotron-3.5-super-vl:free"
    content = json.loads(seen[1].content)["messages"][0]["content"]
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert seen[1].headers["Authorization"] == "Bearer test-openrouter-key"


def test_unusable_payload_falls_through():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "generativelanguage.googleapis.com":
            return httpx.Response(200, json=_gemini("Je pense que c'est un pothos."))
        return httpx.Response(200, json=_openai(_candidats_json("Epipremnum aureum")))

    result = analyze_photo(IMAGE, "image/jpeg", _settings(), transport=_transport(handler))
    assert result.link.startswith("openrouter:")


def test_exhausted_cascade_raises_without_leaking_keys():
    with pytest.raises(LlmError) as excinfo:
        analyze_photo(
            IMAGE, "image/jpeg", _settings(), transport=_transport(lambda r: httpx.Response(429))
        )
    message = str(excinfo.value)
    assert "429" in message
    assert "test-google-key" not in message and "test-openrouter-key" not in message


@pytest.mark.parametrize(
    ("brut", "propre"),
    [
        ("Foug\u00e8re patte de li\u00e8vre", "Fougère patte de lièvre"),  # double-escaped
        ("FougÃ¨re patte de lapin", "Fougère patte de lapin"),  # UTF-8 read as latin-1
        ("Polypode dorÃ©", "Polypode doré"),
        ("Fougère\u0000 patte de lapin", "Fougère patte de lapin"),  # control character
        ("Fougère patte de lapin", "Fougère patte de lapin"),  # already clean: untouched
    ],
)
def test_garbled_names_from_the_model_are_repaired(brut, propre):
    text = json.dumps({"candidats": [{"espece": "Phlebodium aureum", "nom_courant": brut, "confiance": 0.9}]})
    result = analyze_photo(
        IMAGE, "image/jpeg", _settings(), transport=_transport(lambda r: httpx.Response(200, json=_gemini(text)))
    )
    assert result.candidats[0].nom_courant == propre


def test_vision_trace_carries_tokens_and_fallen_links():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "generativelanguage.googleapis.com":
            return httpx.Response(503)
        payload = _openai(_candidats_json("Epipremnum aureum"))
        payload["usage"] = {"prompt_tokens": 900, "completion_tokens": 30}
        return httpx.Response(200, json=payload)

    trace = analyze_photo(IMAGE, "image/jpeg", _settings(), transport=_transport(handler)).trace
    assert trace.maillon.startswith("openrouter:")
    assert trace.echecs == ("google:gemini-flash-lite-latest: HTTP 503",)
    assert (trace.tokens_entree, trace.tokens_sortie) == (900, 30)


def test_exhausted_vision_error_carries_its_trace():
    with pytest.raises(LlmError) as excinfo:
        analyze_photo(
            IMAGE, "image/jpeg", _settings(), transport=_transport(lambda r: httpx.Response(429))
        )
    assert excinfo.value.trace.maillon is None
    assert excinfo.value.trace.echecs
