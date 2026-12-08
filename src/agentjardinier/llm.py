"""Isolated LLM interface (issue #10, ADR 0006): the rest of the code speaks
to ONE contract (``generate``); engines change with one env line.

Locked verdict (grilling 2026-11-18, traced on the issue):

- Three required keys - OpenRouter, z.ai platform, Google AI Studio (free
  tier; NOT Google Cloud). Secrets never logged, never in the repo.
- Cascade of six links, ONE attempt each, 60 s timeout per call (starting
  point, re-evaluated on dev measurements). The chain IS the retry:
  429 / timeout / 5xx / unusable payload -> next link; exhausted chain ->
  ``LlmError`` with an explicit summary, NEVER invented text.
- Config lives in env, not in code (ADR 0006 promise): ``OPENROUTER_MODELS``,
  ``ZAI_MODELS`` and ``GOOGLE_MODEL`` are comma cascades.
- Two adapters only: OpenAI-compatible (OpenRouter + z.ai share the same
  protocol) and native Gemini (AI Studio has its own format). The z.ai
  coding-plan key stays excluded (ADR 0006).
- Measured defaults (2026-11-18): OpenRouter free pool has no GLM -> the
  z.ai fallback runs on the z.ai platform directly; the only free Gemini
  access is AI Studio. z.ai free flash cascade ``glm-4.7-flash ->
  glm-4.5-flash`` (measured against docs.z.ai pricing); Google default
  ``gemma-4-31b-it`` then ``gemini-flash-latest`` (latest alias, hot-swapped
  with notice - the anti-drift tool for a fallback link). Gemma 4 31B is on
  the AI Studio key: text, vision and ``systemInstruction`` measured on the
  KNAS 2026-12-08, its own quota apart from Gemini Flash.
- The winning link is returned with the result (traced by callers and
  stored with the Conseil in #11 - M5 evaluation surface).
- Every call carries a ``Trace`` (ADR 0011, #23): winning link, fallen
  links with their reason, tokens when the API reports them, duration -
  on the result, or on the ``LlmError`` when the chain is exhausted. The
  callers journal it (cost material of the verdict). Never a key.
"""

import base64
import json
import logging
import re
import time
import unicodedata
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
class Trace:
    """What one cascade call cost: the verdict's cost material (ADR 0011)."""

    maillon: str | None  # winning link; None when the chain is exhausted
    echecs: tuple[str, ...]  # "<link>: <reason>", in cascade order
    tokens_entree: int | None
    tokens_sortie: int | None
    duree_ms: int | None


@dataclass(frozen=True)
class LlmResult:
    """One Conseil text and the cascade link that produced it."""

    text: str
    link: str
    trace: Trace | None = None


class LlmError(Exception):
    """Every cascade link failed; no text was produced (never invented)."""

    def __init__(self, message: str, trace: Trace | None = None) -> None:
        super().__init__(message)
        self.trace = trace


@dataclass(frozen=True)
class _Answer:
    text: str
    tokens_entree: int | None = None
    tokens_sortie: int | None = None


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _openai_tokens(payload: dict) -> tuple[int | None, int | None]:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None, None
    return _count(usage.get("prompt_tokens")), _count(usage.get("completion_tokens"))


def _gemini_tokens(payload: dict) -> tuple[int | None, int | None]:
    usage = payload.get("usageMetadata")
    if not isinstance(usage, dict):
        return None, None
    return _count(usage.get("promptTokenCount")), _count(usage.get("candidatesTokenCount"))


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


@dataclass(frozen=True)
class _Link:
    """One cascade link: where to call, how, and how to read the answer."""

    name: str
    call: Callable[[httpx.Client, str, str], _Answer]


def _openai_compatible_call(
    url: str, headers: dict[str, str], model: str
) -> Callable[[httpx.Client, str, str], _Answer]:
    def call(client: httpx.Client, system: str, prompt: str) -> _Answer:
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
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty completion")
        return _Answer(content, *_openai_tokens(payload))

    return call


def _gemini_call(
    url: str, headers: dict[str, str], model: str
) -> Callable[[httpx.Client, str, str], _Answer]:
    def call(client: httpx.Client, system: str, prompt: str) -> _Answer:
        response = client.post(
            url,
            headers=headers,
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            },
        )
        response.raise_for_status()
        payload = response.json()
        parts = payload["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts)
        if not text.strip():
            raise ValueError("empty completion")
        return _Answer(text, *_gemini_tokens(payload))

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
    for model in _split_models(settings.google_model):
        links.append(
            _Link(
                name=f"google:{model}",
                call=_gemini_call(
                    url=f"{GEMINI_BASE_URL}/models/{model}:generateContent",
                    headers={
                        **_SYSTEM_HEADERS,
                        "x-goog-api-key": settings.google_api_key.get_secret_value(),
                    },
                    model=model,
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
    start = time.monotonic()
    with httpx.Client(timeout=timeout, transport=transport) as client:
        for link in _links(settings):
            try:
                answer = link.call(client, system, prompt)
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
                trace = Trace(
                    maillon=link.name,
                    echecs=tuple(failures),
                    tokens_entree=answer.tokens_entree,
                    tokens_sortie=answer.tokens_sortie,
                    duree_ms=_elapsed_ms(start),
                )
                return LlmResult(text=answer.text, link=link.name, trace=trace)
    raise LlmError(
        "All LLM links failed; no text was produced - " + "; ".join(failures),
        Trace(None, tuple(failures), None, None, _elapsed_ms(start)),
    )


# --- Vision: the photo prefill (issue #21 PR B) -----------------------------
#
# A dedicated cascade (VISION_MODELS, ``provider:model``), measured by
# scripts/probe_vision.py on 2026-11-29 on a CC BY photo of Epipremnum aureum:
# google:gemini-flash-lite-latest 200 in 1.4 s (right), openrouter:nvidia/
# nemotron-3.5-super-vl:free 200 in 7.4 s (right), gemma-4-31b-it:free 429
# (quota, kept last), gemini-flash-latest 503 twice (overloaded, dropped),
# zai:glm-4.6v-flash 200 in 27.8 s but WRONG species (dropped: a wrong link is
# worse than none). The photo is never logged nor stored.

VISION_PROMPT = (
    "Identifie la plante d'intérieur sur la photo. Réponds UNIQUEMENT en JSON :"
    ' {"candidats": [{"espece": "<nom latin binomial>", "nom_courant": "<nom'
    ' français>", "confiance": <0 à 1>}]} avec au plus 3 candidats, du plus au'
    " moins probable. Si ce n'est pas une plante, renvoie une liste vide."
)
MAX_CANDIDATS = 3


@dataclass(frozen=True)
class Candidat:
    espece: str
    nom_courant: str | None
    confiance: float | None


@dataclass(frozen=True)
class VisionResult:
    candidats: list[Candidat]
    link: str
    trace: Trace | None = None


_ECHAPPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_MOJIBAKE = ("Ã", "Â", "â€")


def _texte_propre(valeur: str) -> str:
    """Repair what a free model sometimes garbles in a name (issue #21):
    double-escaped ``\\u00e8`` sequences, UTF-8 read as latin-1
    ("FougÃ¨re"), control characters. A clean text is returned untouched."""
    texte = _ECHAPPE.sub(lambda m: chr(int(m.group(1), 16)), valeur)
    if any(marque in texte for marque in _MOJIBAKE):
        for codec in ("cp1252", "latin-1"):
            try:
                texte = texte.encode(codec).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    texte = "".join(c for c in texte if unicodedata.category(c)[0] != "C")
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", texte)).strip()


def _parse_candidats(text: str) -> list[Candidat]:
    """The model's JSON answer; ValueError when it is not usable at all."""
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    payload = json.loads(raw)
    entries = payload["candidats"]
    if not isinstance(entries, list):
        raise ValueError("candidats must be a list")
    out: list[Candidat] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        espece = entry.get("espece")
        if not isinstance(espece, str) or not espece.strip():
            continue
        nom = entry.get("nom_courant")
        confiance = entry.get("confiance")
        if isinstance(confiance, bool) or not isinstance(confiance, (int, float)):
            confiance = None
        else:
            confiance = min(1.0, max(0.0, float(confiance)))
        nom_propre = _texte_propre(nom) if isinstance(nom, str) else ""
        out.append(
            Candidat(
                espece=_texte_propre(espece),
                nom_courant=nom_propre or None,
                confiance=confiance,
            )
        )
        if len(out) == MAX_CANDIDATS:
            break
    return out


def _vision_call(
    provider: str, model: str, settings: Settings, prompt: str = VISION_PROMPT
) -> Callable[[httpx.Client, bytes, str], _Answer]:
    def call(client: httpx.Client, image: bytes, mime: str) -> _Answer:
        data = base64.b64encode(image).decode("ascii")
        if provider == "google":
            response = client.post(
                f"{GEMINI_BASE_URL}/models/{model}:generateContent",
                headers={**_SYSTEM_HEADERS, "x-goog-api-key": settings.google_api_key.get_secret_value()},
                json={"contents": [{"role": "user", "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": data}},
                ]}]},
            )
            response.raise_for_status()
            payload = response.json()
            parts = payload["candidates"][0]["content"]["parts"]
            return _Answer("".join(part.get("text", "") for part in parts), *_gemini_tokens(payload))
        url, key = (
            (f"{OPENROUTER_BASE_URL}/chat/completions", settings.openrouter_api_key)
            if provider == "openrouter"
            else (f"{ZAI_BASE_URL}/chat/completions", settings.zai_api_key)
        )
        response = client.post(
            url,
            headers={**_SYSTEM_HEADERS, "Authorization": f"Bearer {key.get_secret_value()}"},
            json={"model": model, "messages": [{"role": "user", "content": [
                {"type": "text", "text": VISION_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}},
            ]}]},
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("empty completion")
        return _Answer(content, *_openai_tokens(payload))

    return call


def _vision_cascade[T](
    image: bytes,
    mime: str,
    settings: Settings,
    prompt: str,
    parse: Callable[[str], T],
    *,
    timeout: float,
    transport: httpx.BaseTransport | None,
    exhausted: str,
) -> tuple[T, str, Trace]:
    """Run the vision cascade once per link: parsed answer, winning link, trace.

    One attempt per link, failover on 429 / 5xx / timeout / unusable payload,
    LlmError when exhausted, never an invented answer.
    """
    failures: list[str] = []
    start = time.monotonic()
    with httpx.Client(timeout=timeout, transport=transport) as client:
        for link in settings.vision_models.split(","):
            provider, _, model = link.partition(":")
            try:
                answer = _vision_call(provider, model, settings, prompt)(client, image, mime)
                parsed = parse(answer.text)
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                _log_failure(link, "quota" if status == 429 else "transitoire", f"HTTP {status}")
                failures.append(f"{link}: HTTP {status}")
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                _log_failure(link, "transitoire", type(exc).__name__)
                failures.append(f"{link}: {type(exc).__name__}")
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                _log_failure(link, "unusable payload", type(exc).__name__)
                failures.append(f"{link}: unusable payload")
            else:
                logger.info("Vision link %s served the photo analysis", link)
                trace = Trace(
                    maillon=link,
                    echecs=tuple(failures),
                    tokens_entree=answer.tokens_entree,
                    tokens_sortie=answer.tokens_sortie,
                    duree_ms=_elapsed_ms(start),
                )
                return parsed, link, trace
    raise LlmError(
        f"All vision links failed; {exhausted} - " + "; ".join(failures),
        Trace(None, tuple(failures), None, None, _elapsed_ms(start)),
    )


def analyze_photo(
    image: bytes,
    mime: str,
    settings: Settings,
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
) -> VisionResult:
    """Up to three species candidates for a plant photo, and the winning link.

    Same discipline as ``generate``: one attempt per link, failover on
    429 / 5xx / timeout / unusable payload, LlmError when exhausted, never an
    invented answer. An empty list (not a plant) is a valid answer.
    """
    candidats, link, trace = _vision_cascade(
        image,
        mime,
        settings,
        VISION_PROMPT,
        _parse_candidats,
        timeout=timeout,
        transport=transport,
        exhausted="no candidate was produced",
    )
    return VisionResult(candidats=candidats, link=link, trace=trace)


# --- Vision: observations for the Avis de l'expert (issue #110, ADR 0012) ----
#
# Measured by scripts/probe_vision_symptomes.py on 2026-12-07 (Commons photos
# of mealybugs, powdery mildew, yellowing, leaf scorch, a healthy control):
# google:gemini-flash-lite-latest 5/5 in 0.8-4.7 s, nemotron-3.5-super-vl:free
# 4/5 in 9-20 s (flags the natural variegation of a healthy Pothos), gemma-4
# 429 every call. Hence the prompt asks to leave out the species' normal traits.

OBSERVATION_PROMPT = (
    "Tu observes la photo d'une plante d'intérieur. Décris UNIQUEMENT ce qui est"
    " visible et anormal, sans diagnostic ni traitement. Ne signale PAS les"
    " caractères normaux de la plante (panachure, nervures, forme ou couleur"
    " habituelle des feuilles, jeunes pousses). Réponds UNIQUEMENT en JSON :"
    ' {"plante_visible": <true|false>, "espece_plausible": "<nom latin binomial'
    ' ou null>", "observations": [{"signe": "<ce qui est visible>", "zone":'
    ' "<feuilles|tige|racines|substrat|autre>", "certitude":'
    ' "<net|probable|incertain>"}]} avec au plus 5 observations ; liste vide si'
    " aucun signe anormal."
)
MAX_OBSERVATIONS = 5
ZONES = ("feuilles", "tige", "racines", "substrat", "autre")
CERTITUDES = ("net", "probable", "incertain")


@dataclass(frozen=True)
class Observation:
    signe: str
    zone: str
    certitude: str


@dataclass(frozen=True)
class Observations:
    plante_visible: bool
    espece_plausible: str | None
    observations: tuple[Observation, ...]


@dataclass(frozen=True)
class ObservationResult:
    lecture: Observations
    link: str
    trace: Trace | None = None


def _parse_observations(text: str) -> Observations:
    """The model's JSON answer; ValueError when it breaks the schema."""
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    payload = json.loads(raw)
    visible = payload["plante_visible"]
    entries = payload["observations"]
    if not isinstance(visible, bool) or not isinstance(entries, list):
        raise ValueError("schema")
    out: list[Observation] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("schema")
        signe = entry["signe"]
        if (
            not isinstance(signe, str)
            or not _texte_propre(signe)
            or entry["zone"] not in ZONES
            or entry["certitude"] not in CERTITUDES
        ):
            raise ValueError("schema")
        out.append(Observation(_texte_propre(signe), entry["zone"], entry["certitude"]))
        if len(out) == MAX_OBSERVATIONS:
            break
    espece = payload.get("espece_plausible")
    espece = _texte_propre(espece) if isinstance(espece, str) else ""
    return Observations(visible, espece or None, tuple(out))


def observe_photo(
    image: bytes,
    mime: str,
    settings: Settings,
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
) -> ObservationResult:
    """What a plant photo visibly shows, as structured observations.

    The vision cascade (VISION_MODELS), same discipline as ``analyze_photo``;
    LlmError when exhausted. The photo is never logged nor stored.
    """
    lecture, link, trace = _vision_cascade(
        image,
        mime,
        settings,
        OBSERVATION_PROMPT,
        _parse_observations,
        timeout=timeout,
        transport=transport,
        exhausted="no observation was produced",
    )
    return ObservationResult(lecture=lecture, link=link, trace=trace)
