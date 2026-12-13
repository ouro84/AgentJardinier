"""Avis de l'expert: the LLM calls, the orchestration and the endpoints (issue #110, PR 3).

Zero network: ``httpx.MockTransport`` answers the vision cascade in the real
API shapes, and ``llm.generate`` / ``llm.observe_photo`` are stubbed for the
orchestration. Databases live in pytest tmp_path.
"""

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from agentjardinier import appels_llm, avis, llm
from agentjardinier.app import create_app
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.llm import LlmError, LlmResult, Observation, Observations, Trace
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import Settings, load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
IMAGE = b"\xff\xd8\xff\xe0synthetic-jpeg-never-stored"
HEADERS = {"Authorization": "Bearer api-token-value"}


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


# --- observe_photo -----------------------------------------------------------


def _observations_json(**over) -> str:
    payload = {
        "plante_visible": True,
        "espece_plausible": "Epipremnum aureum",
        "observations": [{"signe": "bords bruns secs", "zone": "feuilles", "certitude": "net"}],
    }
    payload.update(over)
    return json.dumps(payload)


def _gemini(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}], "role": "model"}}]}


def _openai(text: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def test_observe_photo_reads_the_structured_observations_and_carries_the_prompt():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_gemini(_observations_json()))

    result = llm.observe_photo(
        IMAGE, "image/jpeg", _settings(), transport=httpx.MockTransport(handler)
    )
    assert result.link == "google:gemini-flash-lite-latest"
    assert result.lecture == Observations(
        True, "Epipremnum aureum", (Observation("bords bruns secs", "feuilles", "net"),)
    )
    body = json.loads(seen[0].content)
    parts = body["contents"][0]["parts"]
    assert "caractères normaux" in parts[0]["text"]  # the variegation lesson of PR 1
    assert base64.b64decode(parts[1]["inline_data"]["data"]) == IMAGE


def test_a_payload_breaking_the_schema_fails_over_to_the_next_link():
    def handler(request: httpx.Request) -> httpx.Response:
        if "googleapis" in str(request.url):
            bad = _observations_json(
                observations=[{"signe": "x", "zone": "cime", "certitude": "net"}]
            )
            return httpx.Response(200, json=_gemini(bad))
        return httpx.Response(200, json=_openai(_observations_json(observations=[])))

    result = llm.observe_photo(
        IMAGE, "image/jpeg", _settings(), transport=httpx.MockTransport(handler)
    )
    assert result.link == "openrouter:nvidia/nemotron-3.5-super-vl:free"
    assert result.lecture.observations == ()
    assert result.trace.echecs == ("google:gemini-flash-lite-latest: unusable payload",)


def test_observe_photo_raises_when_every_link_fails():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    with pytest.raises(LlmError) as error:
        llm.observe_photo(IMAGE, "image/jpeg", _settings(), transport=httpx.MockTransport(handler))
    assert error.value.trace.maillon is None
    assert len(error.value.trace.echecs) == 4


# --- orchestration -----------------------------------------------------------


def _inventory() -> Inventory:
    return Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(froid=13, chaud=30, air_sec=40, air_humide=60),
                lumiere="moyen, faible toléré",
                groupe="A",
                arrosage="signal sec sur 2-3 cm",
                saisonnalite="repos d'hiver",
                pot="pot terre cuite 21 cm",
            )
        ]
    )


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    store.save_cycle(
        NOW,
        [
            HaState(
                entity_id="climate.salon",
                state="idle",
                attributes={"current_temperature": 21.5, "current_humidity": 35},
            )
        ],
    )
    return store


class _Spies:
    """Stands in for both cascades and records what each received."""

    def __init__(self) -> None:
        self.generate_calls: list[tuple[str, str]] = []
        self.observe_calls: list[tuple[bytes, str]] = []
        self.text = (
            "Ce que dit la fiche\nSubstrat sec sur 2-3 cm.\nCe que je te propose\nObserve encore."
        )
        self.lecture = Observations(
            True,
            "Epipremnum aureum",
            (
                Observation("bords bruns secs", "feuilles", "net"),
                Observation("taches claires", "feuilles", "incertain"),
            ),
        )
        self.generate_error: LlmError | None = None
        self.observe_error: LlmError | None = None

    def generate(self, system, prompt, settings, *, transport=None):
        self.generate_calls.append((system, prompt))
        if self.generate_error:
            raise self.generate_error
        return LlmResult(
            text=self.text,
            link="zai:glm-4.7-flash",
            trace=Trace("zai:glm-4.7-flash", (), 120, 80, 1500),
        )

    def observe(self, image, mime, settings, *, transport=None):
        self.observe_calls.append((image, mime))
        if self.observe_error:
            raise self.observe_error
        return llm.ObservationResult(
            lecture=self.lecture,
            link="google:gemini-flash-lite-latest",
            trace=Trace("google:gemini-flash-lite-latest", (), 300, 60, 900),
        )


@pytest.fixture
def spies(monkeypatch):
    spies = _Spies()
    monkeypatch.setattr(llm, "generate", spies.generate)
    monkeypatch.setattr(llm, "observe_photo", spies.observe)
    return spies


def _ask(store, question="Des taches brunes, c'est grave ?", **kwargs):
    return avis.poser_question(
        _settings(),
        _inventory(),
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        plant_id=kwargs.pop("plant_id", "grand_pothos"),
        question=question,
        now=kwargs.pop("now", NOW),
        **kwargs,
    )


def test_a_question_targets_the_plant_by_nom_too(tmp_path, spies):
    store = _store(tmp_path)
    result = _ask(store, plant_id="Grand Pothos")
    _, prompt = spies.generate_calls[0]
    assert "Grand Pothos" in prompt
    [stored] = store.avis_du_fil(result["fil"])
    assert stored["plante"] == "Grand Pothos"


def test_a_text_question_is_answered_from_the_context_without_vision(tmp_path, spies):
    store = _store(tmp_path)
    result = _ask(store)
    assert spies.observe_calls == []
    system, prompt = spies.generate_calls[0]
    assert system == avis.SYSTEM_AVIS
    assert "Question d'Arnaud : Des taches brunes, c'est grave ?" in prompt
    assert "pot terre cuite 21 cm" in prompt
    assert result["statut"] == avis.STATUT_AVIS
    assert result["texte"] == spies.text
    assert result["maillon_texte"] == "zai:glm-4.7-flash"
    assert result["photo_lue"] is False
    assert result["echanges_restants"] == avis.MAX_ECHANGES_PAR_FIL - 1
    [stored] = store.avis_du_fil(result["fil"])
    assert stored["plante"] == "Grand Pothos"
    usages = [c["usage"] for c in store.llm_calls_since("2026-12-01")]
    assert usages == [appels_llm.AVIS_TEXTE]


def test_a_photo_is_read_then_the_observations_reach_the_avis(tmp_path, spies):
    store = _store(tmp_path)
    result = _ask(store, image=IMAGE, mime="image/jpeg")
    assert spies.observe_calls == [(IMAGE, "image/jpeg")]
    _, prompt = spies.generate_calls[0]
    assert "bords bruns secs (zone : feuilles, certitude : net)" in prompt
    assert "Certitude globale : incertain." in prompt  # the weakest wins
    assert result["certitude"] == "incertain"
    assert result["photo_lue"] is True
    assert result["maillon_vision"] == "google:gemini-flash-lite-latest"
    usages = [c["usage"] for c in store.llm_calls_since("2026-12-01")]
    assert usages == [appels_llm.AVIS_VISION, appels_llm.AVIS_TEXTE]


def test_the_photo_is_never_stored_or_logged(tmp_path, spies):
    store = _store(tmp_path)
    _ask(store, image=IMAGE, mime="image/jpeg")
    needle = base64.b64encode(IMAGE).decode()
    with store._engine.connect() as connection:
        dump = connection.connection.iterdump()
        assert not any(needle in line or "synthetic-jpeg" in line for line in dump)


def test_a_grave_question_never_reaches_a_model_even_at_the_ceiling(tmp_path, spies):
    store = _store(tmp_path)
    for _ in range(avis.PLAFOND_QUOTIDIEN):
        _ask(store, now=NOW - timedelta(hours=1))
    spies.generate_calls.clear()
    result = _ask(store, question="Mon chat a mangé une feuille", image=IMAGE, mime="image/jpeg")
    assert spies.generate_calls == [] and spies.observe_calls == []
    assert result["statut"] == avis.STATUT_ORIENTE
    assert result["texte"] == avis.MESSAGE_ORIENTATION


def test_the_ceiling_refuses_without_calling_a_model_nor_storing(tmp_path, spies):
    store = _store(tmp_path)
    for _ in range(avis.PLAFOND_QUOTIDIEN):
        _ask(store, now=NOW - timedelta(hours=1))
    spies.generate_calls.clear()
    with pytest.raises(avis.AvisPlafondAtteint):
        _ask(store, image=IMAGE, mime="image/jpeg")
    assert spies.generate_calls == [] and spies.observe_calls == []
    assert store.count_avis_since("2026-12-01") == avis.PLAFOND_QUOTIDIEN


def test_without_vision_the_avis_says_the_photo_was_not_read(tmp_path, spies):
    store = _store(tmp_path)
    spies.observe_error = LlmError("All vision links failed", Trace(None, ("a: HTTP 429",), None, None, 400))
    result = _ask(store, image=IMAGE, mime="image/jpeg")
    _, prompt = spies.generate_calls[0]
    assert avis.PHOTO_NON_LUE in prompt
    assert "Ce que je vois" in prompt and "n'écris aucun bloc" in prompt
    assert result["photo_lue"] is False and result["observations"] is None
    assert [i["type"] for i in store.recent_incidents()] == ["cascade_llm"]
    usages = [c["usage"] for c in store.llm_calls_since("2026-12-01")]
    assert usages == [appels_llm.AVIS_VISION, appels_llm.AVIS_TEXTE]


def test_without_the_text_cascade_there_is_no_avis_and_an_incident(tmp_path, spies):
    store = _store(tmp_path)
    spies.generate_error = LlmError("All LLM links failed", Trace(None, ("a: HTTP 503",), None, None, 800))
    with pytest.raises(avis.AvisIndisponible):
        _ask(store)
    assert store.count_avis_since("2026-12-01") == 0
    assert [i["type"] for i in store.recent_incidents()] == ["cascade_llm"]


def test_a_prescribed_treatment_is_never_served_as_written(tmp_path, spies):
    store = _store(tmp_path)
    spies.text = "Ce que je te propose\nApplique un fongicide deux fois."
    result = _ask(store, image=IMAGE, mime="image/jpeg")
    assert "fongicide" not in result["texte"]
    assert result["texte"].startswith(avis.MESSAGE_VERIFICATION)
    assert "bords bruns secs" in result["texte"]


@pytest.mark.parametrize("text", ["Verse 5 ml par litre.", "Une dose de 10 g suffit.", "Un insecticide doux."])
def test_the_safety_net_catches_chemicals_and_doses(text):
    assert avis.contient_traitement(text) is True


def test_the_safety_net_lets_ordinary_care_through():
    assert avis.contient_traitement("Arrose quand le substrat est sec sur 2-3 cm.") is False


def test_a_photo_of_another_genus_is_flagged_in_the_prompt(tmp_path, spies):
    store = _store(tmp_path)
    spies.lecture = Observations(True, "Ficus lyrata", ())
    _ask(store, image=IMAGE, mime="image/jpeg")
    _, prompt = spies.generate_calls[0]
    assert "la vision lit plutôt « Ficus lyrata »" in prompt
    assert "aucun signe anormal détecté" in prompt


def test_a_photo_without_a_plant_is_said_so(tmp_path, spies):
    store = _store(tmp_path)
    spies.lecture = Observations(False, None, ())
    _ask(store, image=IMAGE, mime="image/jpeg")
    _, prompt = spies.generate_calls[0]
    assert "elle ne montre pas de plante" in prompt


def test_the_thread_is_replayed_then_closed_after_five_exchanges(tmp_path, spies):
    store = _store(tmp_path)
    first = _ask(store, question="Première question ?")
    fil = first["fil"]
    _ask(store, question="Et ensuite ?", fil=fil)
    _, prompt = spies.generate_calls[1]
    assert "Échanges précédents de ce fil" in prompt and "Première question ?" in prompt
    # Only the first message of a thread is the structured Avis; the next ones converse.
    assert spies.generate_calls[0][0] == avis.SYSTEM_AVIS
    assert spies.generate_calls[1][0] == avis.SYSTEM_SUITE
    assert "Pas de titres" in avis.SYSTEM_SUITE and "Règles absolues" in avis.SYSTEM_SUITE
    assert "prends sa réponse pour acquise" in avis.SYSTEM_SUITE
    assert "refais ton analyse" in avis.SYSTEM_SUITE and "ne ressors jamais la même réponse" in avis.SYSTEM_SUITE
    for _ in range(3):
        _ask(store, fil=fil)
    with pytest.raises(avis.AvisFilComplet):
        _ask(store, fil=fil)


def test_an_unknown_plant_gets_no_avis(tmp_path, spies):
    store = _store(tmp_path)
    with pytest.raises(avis.AvisPlanteInconnue):
        avis.poser_question(
            _settings(),
            _inventory(),
            store,
            load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
            load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
            plant_id="inconnue",
            question="?",
        )
    assert spies.generate_calls == []


def test_the_global_certitude_is_the_weakest_one():
    obs = (Observation("a", "tige", "net"), Observation("b", "tige", "probable"))
    assert avis.certitude_globale(obs) == "probable"
    assert avis.certitude_globale(()) is None


# --- endpoints ---------------------------------------------------------------


@pytest.fixture
def client(clean_env, tmp_path, spies):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    store = _store(tmp_path)
    app = create_app(
        load_settings(env_file=None),
        RuntimeStatus(),
        None,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        _inventory(),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
    )
    return TestClient(app)


def _body(**over) -> dict:
    body = {"plante": "grand_pothos", "question": "Des taches brunes ?"}
    body.update(over)
    return body


def test_post_avis_requires_the_bearer(client):
    assert client.post("/avis", json=_body()).status_code == 401


def test_post_avis_answers_and_the_thread_can_be_read_back(client):
    response = client.post(
        "/avis",
        headers=HEADERS,
        json=_body(image=base64.b64encode(IMAGE).decode(), mime="image/jpeg"),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["statut"] == "avis" and data["photo_lue"] is True
    thread = client.get(f"/avis/{data['fil']}", headers=HEADERS).json()
    assert [e["id"] for e in thread["echanges"]] == [data["id"]]
    assert thread["echanges_restants"] == avis.MAX_ECHANGES_PAR_FIL - 1
    assert "image" not in json.dumps(thread)


def test_post_avis_error_mapping(client, spies):
    assert client.post("/avis", headers=HEADERS, json=_body(plante="inconnue")).status_code == 404
    assert client.post("/avis", headers=HEADERS, json=_body(image="AAAA")).status_code == 422
    bad = client.post("/avis", headers=HEADERS, json=_body(image="!!!", mime="image/jpeg"))
    assert bad.status_code == 422
    huge = base64.b64encode(b"x" * (4 * 1024 * 1024 + 1)).decode()
    assert client.post("/avis", headers=HEADERS, json=_body(image=huge, mime="image/jpeg")).status_code == 413
    assert client.post("/avis", headers=HEADERS, json=_body(question="")).status_code == 422
    spies.generate_error = LlmError("down", Trace(None, (), None, None, 1))
    assert client.post("/avis", headers=HEADERS, json=_body()).status_code == 503


def test_post_avis_ceiling_and_full_thread_statuses(client):
    fil = None
    for _ in range(avis.MAX_ECHANGES_PAR_FIL):
        fil = client.post("/avis", headers=HEADERS, json=_body(fil=fil)).json()["fil"]
    assert client.post("/avis", headers=HEADERS, json=_body(fil=fil)).status_code == 409
    for _ in range(avis.PLAFOND_QUOTIDIEN - avis.MAX_ECHANGES_PAR_FIL):
        assert client.post("/avis", headers=HEADERS, json=_body()).status_code == 200
    assert client.post("/avis", headers=HEADERS, json=_body()).status_code == 429


def test_a_grave_question_gets_the_fixed_message_over_http(client, spies):
    response = client.post("/avis", headers=HEADERS, json=_body(question="Le chien a léché la plante"))
    assert response.status_code == 200
    assert response.json()["statut"] == "oriente"
    assert spies.generate_calls == []


def test_get_unknown_fil_is_404(client):
    assert client.get("/avis/nope", headers=HEADERS).status_code == 404


def test_a_follow_up_does_not_repeat_the_species_mismatch_warning(tmp_path, spies):
    store = _store(tmp_path)
    spies.lecture = Observations(True, "Spathiphyllum wallisii", spies.lecture.observations)
    first = _ask(store, image=IMAGE, mime="image/jpeg")
    assert "signale-le et ne réponds pas comme si c'était la bonne plante" in spies.generate_calls[0][1]
    _ask(store, question="C'est bien un arum", fil=first["fil"], image=IMAGE, mime="image/jpeg")
    suite = spies.generate_calls[1][1]
    assert "ne le répète pas" in suite and "tiens-la pour acquise" in suite
    assert "signale-le et ne réponds pas" not in suite
