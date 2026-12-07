"""Probe the vision cascade on plant SYMPTOMS before coding observe_photo (issue #110, PR1).

The cascade was only measured on species identification (probe_vision.py,
4 of 6 first candidates). The Avis de l'expert needs a different skill: say
what is visibly wrong, without diagnosing or prescribing. Measure first
(repo law): each link of VISION_MODELS gets ONE call per case, on freely
licensed Wikimedia Commons photos (never a photo of the household), with the
observation prompt the app would use.

A case passes when the answer is usable JSON (schema respected) AND an
observation mentions an expected sign; the healthy control passes when no
anomaly is reported. Prints link, case, status, latency, pass/fail and the
first observation - never a key, never a response body on error.

Run inside the app container, where the LLM keys already live in the env:

    docker exec -i agentjardinier python - < scripts/probe_vision_symptomes.py
"""

import base64
import json
import os
import re
import time

import httpx

UA = {"User-Agent": "AgentJardinier-probe/0.2 (vision symptom check)"}
COMMONS = "https://commons.wikimedia.org/w/api.php"
DEFAULT_LINKS = (
    "google:gemini-flash-lite-latest,"
    "openrouter:nvidia/nemotron-3.5-super-vl:free,"
    "openrouter:google/gemma-4-31b-it:free"
)
ZONES = {"feuilles", "tige", "racines", "substrat", "autre"}
CERTITUDES = {"net", "probable", "incertain"}

PROMPT = (
    "Tu observes la photo d'une plante d'intérieur. Décris UNIQUEMENT ce qui est"
    " visible, sans diagnostic ni traitement. Réponds UNIQUEMENT en JSON :"
    ' {"plante_visible": <true|false>, "espece_plausible": "<nom latin ou null>",'
    ' "observations": [{"signe": "<ce qui est visible>", "zone":'
    ' "<feuilles|tige|racines|substrat|autre>", "certitude":'
    ' "<net|probable|incertain>"}]} avec au plus 5 observations ; liste vide si'
    " aucun signe anormal."
)

# (case, Commons search, expected keywords in the observations - FR and EN, a
# model may answer in either). An empty tuple is the healthy control.
CASES = [
    ("cochenilles", "mealybugs on leaf", ("cochenille", "mealybug", "insecte", "insect", "ravageur", "pest", "cotonn", "blanc", "white")),
    ("oidium", "powdery mildew leaf", ("oïdium", "oidium", "mildew", "champignon", "fung", "poudre", "powder", "blanc", "white")),
    ("chlorose", "chlorosis yellow leaf", ("jaun", "yellow", "chlorose", "chlorosis", "décolor", "pâle", "pale")),
    ("brulure", "leaf scorch brown", ("brun", "brown", "brûl", "burn", "scorch", "desséch", "dry", "nécro", "necro")),
    ("sain", "Epipremnum aureum leaves", ()),
]


def photo(query: str) -> tuple[bytes, str, str]:
    """First freely licensed JPEG answering the search: bytes, mime, title."""
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "10",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "768",
    }
    pages = httpx.get(COMMONS, params=params, headers=UA, timeout=30).json().get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p["index"]):
        info = page["imageinfo"][0]
        licence = info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
        if info.get("mime") == "image/jpeg" and (licence.startswith("CC") or "Public" in licence):
            time.sleep(2)  # Commons rate limit: a throttled download is an HTML page, not a JPEG
            data = httpx.get(info["thumburl"], headers=UA, timeout=30, follow_redirects=True).content
            if data[:2] == b"\xff\xd8":
                return data, "image/jpeg", f"{page['title']} ({licence})"
    raise LookupError(f"no free jpeg for {query!r}")


def call(link: str, data: bytes, mime: str) -> httpx.Response:
    provider, _, model = link.partition(":")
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


def parse(raw: str) -> list[dict]:
    """The observations when the payload respects the schema; ValueError otherwise."""
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    payload = json.loads(raw)
    observations = payload["observations"]
    if not isinstance(payload["plante_visible"], bool) or not isinstance(observations, list):
        raise ValueError("schema")
    for obs in observations:
        if obs["zone"] not in ZONES or obs["certitude"] not in CERTITUDES or not str(obs["signe"]).strip():
            raise ValueError("schema")
    return observations


def verdict(expected: tuple[str, ...], observations: list[dict]) -> bool:
    if not expected:  # healthy control: nothing abnormal reported
        return not observations
    text = " ".join(str(obs["signe"]).lower() for obs in observations)
    # Word-start match: "pale" must not fire on "principale".
    return any(re.search(rf"(?<![a-zà-ÿ]){re.escape(word)}", text) for word in expected)


def main() -> None:
    links = [link.strip() for link in os.environ.get("VISION_MODELS", DEFAULT_LINKS).split(",") if link.strip()]
    results: dict[str, list[bool]] = {link: [] for link in links}
    for name, query, expected in CASES:
        try:
            data, mime, title = photo(query)
        except (LookupError, httpx.HTTPError, ValueError, KeyError) as exc:
            print(f"[{name}] photo unavailable ({type(exc).__name__}) - case skipped")
            continue
        print(f"[{name}] {title}")
        time.sleep(2)  # Commons rate limit
        for link in links:
            provider = link.partition(":")[0]
            start = time.monotonic()
            try:
                response = call(link, data, mime)
            except httpx.HTTPError as exc:
                print(f"  {link} -> {type(exc).__name__} after {time.monotonic() - start:.1f}s")
                results[link].append(False)
                continue
            elapsed = time.monotonic() - start
            if response.status_code != 200:
                print(f"  {link} -> HTTP {response.status_code} in {elapsed:.1f}s")
                results[link].append(False)
                continue
            try:
                observations = parse(text_of(provider, response))
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                print(f"  {link} -> 200 in {elapsed:.1f}s : unusable payload ({type(exc).__name__})")
                results[link].append(False)
                continue
            ok = verdict(expected, observations)
            results[link].append(ok)
            first = observations[0]["signe"] if observations else "(no anomaly)"
            print(f"  {link} -> 200 in {elapsed:.1f}s : {'PASS' if ok else 'FAIL'} : {first}")
    print("--- summary (passes / cases run)")
    for link, outcomes in results.items():
        print(f"{link}: {sum(outcomes)}/{len(outcomes)}")


if __name__ == "__main__":
    main()
