"""Probe the free vision models before wiring VISION_MODELS (issue #21 PR B).

Measure first (repo law): each candidate link gets ONE call with a freely
licensed plant photo from Wikimedia Commons (never a photo of the household)
and the same JSON prompt the app will use. Prints link, HTTP status, latency
and the species answered - never a key, never a response body on error.

Run inside the app container, where the LLM keys already live in the env:

    docker exec -i agentjardinier python - < scripts/probe_vision.py
"""

import base64
import json
import os
import time

import httpx

UA = {"User-Agent": "AgentJardinier-probe/0.1 (vision link check)"}
COMMONS = "https://commons.wikimedia.org/w/api.php"
CATEGORY = "Category:Epipremnum aureum"  # expected answer: Epipremnum aureum

PROMPT = (
    "Identifie la plante d'intérieur sur la photo. Réponds UNIQUEMENT en JSON :"
    ' {"candidats": [{"espece": "<nom latin binomial>", "nom_courant": "<nom'
    ' français>", "confiance": <0 à 1>}]} avec au plus 3 candidats, du plus au'
    " moins probable. Si ce n'est pas une plante, renvoie une liste vide."
)

# Candidates measured on 2026-11-29 from each provider's live model list
# (free tier, image input): OpenRouter /api/v1/models, Gemini ListModels.
CANDIDATES = [
    ("google", "gemini-flash-latest"),
    ("google", "gemini-flash-lite-latest"),
    ("google", "gemini-3.5-flash-lite"),
    ("openrouter", "google/gemma-4-31b-it:free"),
    ("openrouter", "google/gemma-4-26b-a4b-it:free"),
    ("openrouter", "nvidia/nemotron-3.5-super-vl:free"),
    ("zai", "glm-4.6v-flash"),
]


def photo() -> tuple[bytes, str]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "categorymembers",
        "gcmtitle": CATEGORY,
        "gcmtype": "file",
        "gcmlimit": "20",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "768",
    }
    pages = httpx.get(COMMONS, params=params, headers=UA, timeout=30).json()["query"]["pages"]
    for page in sorted(pages.values(), key=lambda p: p["title"]):
        info = page["imageinfo"][0]
        if info.get("mime") == "image/jpeg":
            licence = info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
            print(f"photo: {page['title']} ({licence})")
            data = httpx.get(info["thumburl"], headers=UA, timeout=30, follow_redirects=True).content
            return data, "image/jpeg"
    raise SystemExit("no jpeg in the category")


def call(provider: str, model: str, data: bytes, mime: str) -> httpx.Response:
    b64 = base64.b64encode(data).decode()
    if provider == "google":
        return httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": os.environ["GOOGLE_API_KEY"]},
            json={"contents": [{"role": "user", "parts": [
                {"text": PROMPT}, {"inline_data": {"mime_type": mime, "data": b64}}]}]},
            timeout=90,
        )
    url, key = {
        "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"),
        "zai": ("https://api.z.ai/api/paas/v4/chat/completions", "ZAI_API_KEY"),
    }[provider]
    return httpx.post(
        url,
        headers={"Authorization": f"Bearer {os.environ[key]}"},
        json={"model": model, "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]},
        timeout=90,
    )


def text_of(provider: str, response: httpx.Response) -> str:
    body = response.json()
    if provider == "google":
        return "".join(p.get("text", "") for p in body["candidates"][0]["content"]["parts"])
    return body["choices"][0]["message"]["content"] or ""


def main() -> None:
    data, mime = photo()
    for provider, model in CANDIDATES:
        start = time.monotonic()
        try:
            response = call(provider, model, data, mime)
        except httpx.HTTPError as exc:
            print(f"{provider}:{model} -> {type(exc).__name__} after {time.monotonic() - start:.1f}s")
            continue
        elapsed = time.monotonic() - start
        if response.status_code != 200:
            print(f"{provider}:{model} -> HTTP {response.status_code} in {elapsed:.1f}s")
            continue
        try:
            raw = text_of(provider, response).strip()
            raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            first = json.loads(raw)["candidats"][0]
            answer = f"{first.get('espece')} / {first.get('nom_courant')} ({first.get('confiance')})"
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            answer = f"unusable payload ({type(exc).__name__})"
        print(f"{provider}:{model} -> 200 in {elapsed:.1f}s : {answer}")


if __name__ == "__main__":
    main()
