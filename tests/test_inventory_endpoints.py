"""M3 UI surfaces: /inventory (read+write), fiche, /activity, /journal, ratings.

Zero network: a real SQLite store on tmp_path, snapshots fed from the M0
fixtures, thresholds and calendar from the shipped config, and a real
inventory.yaml on tmp_path so the write path exercises the actual file
(grilling Q1: validate before write, atomic rename, live reload).
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
import yaml
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.calendar import load_calendar
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import load_inventory
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": "Bearer api-token-value"}

INVENTORY_YAML = """\
plants:
  - id: grand_pothos
    nom: Grand Pothos
    espece: Epipremnum aureum
    piece: climate.salon
    exigences:
      froid: 13
      chaud: 30
      air_sec: 40
      air_humide: 60
    lumiere: moyen
    groupe: A
    arrosage: sec sur 2-3 cm
    saisonnalite: repos hivernal
  - id: plante_zz
    nom: Plante ZZ
    espece: Zamioculcas zamiifolia
    piece: climate.salon
    exigences:
      air_sec: 25
    lumiere: faible a fort indirect
    groupe: C
    arrosage: terreau sec complet
    saisonnalite: hiver quasi sec
"""


def _fixture_states() -> list[HaState]:
    airzone = json.loads((FIXTURES / "airzone_climate.json").read_text(encoding="utf-8"))
    weather = json.loads(
        (FIXTURES / "weather_forecast_maison.json").read_text(encoding="utf-8")
    )
    return [HaState.model_validate(obj) for obj in [*airzone, weather]]


@pytest.fixture
def harness(clean_env, tmp_path):
    """Full M3 harness: writable inventory file + every surface loaded."""
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    inventory_path = tmp_path / "inventory.yaml"
    inventory_path.write_text(INVENTORY_YAML, encoding="utf-8")
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    inventory = load_inventory(inventory_path)
    thresholds = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")
    calendar = load_calendar(REPO_ROOT / "config" / "calendar.yaml")
    app = create_app(
        settings,
        RuntimeStatus(),
        None,
        store,
        thresholds,
        inventory,
        calendar,
        inventory_path=inventory_path,
    )
    return store, inventory_path, TestClient(app)


def _seed_snapshots(store: SqliteSnapshotStore) -> None:
    store.save_cycle(datetime(2026, 1, 15, 10, 0, tzinfo=UTC), _fixture_states())


def test_requires_bearer(harness):
    _store, _path, client = harness
    assert client.get("/inventory").status_code == 401
    assert client.post("/inventory/plants", json={}).status_code == 401
    assert client.get("/activity").status_code == 401
    assert client.get("/journal").status_code == 401


def test_inventory_is_503_before_first_snapshot(harness):
    _store, _path, client = harness
    response = client.get("/inventory", headers=HEADERS)
    assert response.status_code == 503


def test_inventory_carries_per_plant_states_and_inheritance(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    body = client.get("/inventory", headers=HEADERS).json()
    assert body["compteurs"]["plantes"] == 2
    plants = {p["id"]: p for p in body["plants"]}
    # Same room, different resolved thresholds: ZZ inherits froid from the
    # room, pothos overrides every key - that IS the dégradé mode.
    zz = plants["plante_zz"]
    # ADR 0008: the ZZ fiche carries froid (12 °C), the plant does not.
    assert zz["exigences"]["froid"]["source"] == "espece"
    assert zz["exigences"]["air_sec"]["source"] == "plante"
    assert zz["exigences"]["air_sec"]["valeur"] == 25
    pothos = plants["grand_pothos"]
    assert pothos["exigences"]["air_sec"]["source"] == "plante"
    assert pothos["resolved"]["air_sec"] == 40
    # Declarations absent: every type is null.
    assert pothos["declarations"]["arrosage"] is None
    assert pothos["retards"] == []


def test_plant_payload_carries_identity_fields_and_season_frequency(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    body = client.get("/inventory", headers=HEADERS).json()
    zz = next(p for p in body["plants"] if p["id"] == "plante_zz")
    # Identity fields (DA-redesign grilling Q13): absent from the fixture
    # file -> null in the payload, never invented.
    assert zz["emplacement"] is None
    assert zz["pot_matiere"] is None
    assert zz["date_acquisition"] is None
    assert zz["substrat"] is None
    assert zz["humidite_cible"] is None
    # Season frequency is derived from the calendar (group + month) - a
    # derived truth, never a stored guess.
    assert isinstance(zz["arrosage_frequence_jours"], int)
    assert zz["arrosage_frequence_jours"] > 0


def test_plant_create_accepts_identity_fields_and_writes_the_slugs(harness):
    _store, path, client = harness
    payload = {
        "nom": "Nouvelle Plante",
        "espece": "Chlorophytum comosum",
        "piece": "climate.salon",
        "exigences": {"air_sec": 30},
        "lumiere": "moyen",
        "groupe": "A",
        "arrosage": "sec en surface",
        "saisonnalite": "croissance printanière",
        "emplacement": "près fenêtre",
        "pot_matiere": "plastique",
        "date_acquisition": "2025-05-01",
        "substrat": "terreau universel",
        "humidite_cible": 40,
    }
    response = client.post("/inventory/plants", headers=HEADERS, json=payload)
    assert response.status_code == 201
    yaml_text = path.read_text(encoding="utf-8")
    assert "emplacement: près fenêtre" in yaml_text
    assert "pot_matiere: plastique" in yaml_text
    assert "date_acquisition: '2025-05-01'" in yaml_text
    assert "humidite_cible: 40" in yaml_text
    # The closed vocabulary is enforced on the write path too.
    bad = {**payload, "nom": "Encore Une Plante", "pot_matiere": "terre cuite"}
    assert (
        client.post("/inventory/plants", headers=HEADERS, json=bad).status_code
        == 422
    )


def test_inventory_conseil_and_declarations_after_writes(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    il_ya_5_jours = (datetime.now(UTC) - timedelta(days=5)).isoformat()
    store.create_declaration(
        plante="Grand Pothos", type_="arrosage", date_declaree=il_ya_5_jours
    )
    store.create_advice(
        plante="Grand Pothos",
        maillon="conseil",
        texte="Rapprochez la plante de la fenetre.",
        horodatage="2026-01-14T19:00:00+00:00",
    )
    body = client.get("/inventory", headers=HEADERS).json()
    pothos = next(p for p in body["plants"] if p["id"] == "grand_pothos")
    assert pothos["declarations"]["arrosage"]["jours"] == 5
    assert pothos["conseil"]["texte"] == "Rapprochez la plante de la fenetre."


def test_fiche_merges_history_and_totals(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    store.create_declaration(
        plante="Grand Pothos", type_="arrosage", date_declaree="2026-01-10T08:00:00+00:00"
    )
    store.create_advice(
        plante="Grand Pothos",
        maillon="conseil",
        texte="Un conseil.",
        horodatage="2026-01-14T19:00:00+00:00",
    )
    body = client.get("/inventory/plants/grand_pothos", headers=HEADERS).json()
    assert body["plante"]["nom"] == "Grand Pothos"
    assert body["total"] == 2
    dates = [entry["date"] for entry in body["historique"]]
    assert dates == sorted(dates, reverse=True)  # antichronologique
    types = {entry["type"] for entry in body["historique"]}
    assert types == {"declaration", "conseil"}


def test_fiche_404_on_unknown_plant(harness):
    _store, _path, client = harness
    response = client.get("/inventory/plants/absent", headers=HEADERS)
    assert response.status_code == 404


def test_create_writes_yaml_and_reloads_live_inventory(harness):
    store, path, client = harness
    _seed_snapshots(store)
    response = client.post(
        "/inventory/plants",
        json={
            "nom": "Kalanchoé",
            "espece": "Kalanchoe blossfeldiana",
            "piece": "climate.salon",
            "exigences": {"froid": 10, "air_sec": 25},
            "lumiere": "vif indirect",
            "groupe": "C",
            "arrosage": "sec complet puis a fond",
            "saisonnalite": "hiver sec",
        },
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["id"] == "kalanchoe"  # accent-free slug
    # The file on disk is valid and carries the new plant.
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert [p["id"] for p in raw["plants"]] == [
        "grand_pothos",
        "plante_zz",
        "kalanchoe",
    ]
    # ADR 0008: thresholds equal to the Kalanchoé fiche are not copied.
    assert "exigences" not in raw["plants"][2]
    assert raw["plants"][2]["lumiere"] == "vif indirect"  # a real override
    # The live inventory is swapped: GET sees three plants, no restart.
    body = client.get("/inventory", headers=HEADERS).json()
    assert body["compteurs"]["plantes"] == 3


def test_create_slug_deduplicates(harness):
    store, path, client = harness
    _seed_snapshots(store)
    first = client.post(
        "/inventory/plants",
        json={
            "nom": "Nouvelle plante",
            "espece": "Ficus lyrata",
            "piece": "climate.salon",
            "exigences": {},
            "lumiere": "vif",
            "groupe": "B",
            "arrosage": "signal sec",
            "saisonnalite": "repos hiver",
        },
        headers=HEADERS,
    )
    # Same slug once punctuation is stripped, but a genuinely different nom:
    # the slug dedups (suffix _2), the nom does not clash.
    second = client.post(
        "/inventory/plants",
        json={
            "nom": "nouvelle plante !",
            "espece": "Ficus lyrata",
            "piece": "climate.salon",
            "exigences": {},
            "lumiere": "vif",
            "groupe": "B",
            "arrosage": "signal sec",
            "saisonnalite": "repos hiver",
        },
        headers=HEADERS,
    )
    assert first.status_code == 201 and second.status_code == 201
    assert second.json()["id"] == "nouvelle_plante_2"  # case-insensitive slug dedup
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert len(raw["plants"]) == 4


def test_create_rejects_duplicate_nom_without_writing(harness):
    store, path, client = harness
    _seed_snapshots(store)
    before = path.read_text(encoding="utf-8")
    response = client.post(
        "/inventory/plants",
        json={
            "nom": "grand pothos",  # exact case-insensitive clash
            "espece": "Epipremnum aureum",
            "piece": "climate.salon",
            "exigences": {},
            "lumiere": "moyen",
            "groupe": "A",
            "arrosage": "signal sec",
            "saisonnalite": "repos",
        },
        headers=HEADERS,
    )
    assert response.status_code == 409
    assert path.read_text(encoding="utf-8") == before  # nothing touched the disk


def test_create_rejects_invalid_thresholds_before_any_write(harness):
    store, path, client = harness
    _seed_snapshots(store)
    before = path.read_text(encoding="utf-8")
    response = client.post(
        "/inventory/plants",
        json={
            "nom": "Fougere",
            "espece": "Nephrolepis exaltata",
            "piece": "climate.salon",
            "exigences": {"air_sec": 60, "air_humide": 40},  # inverted pair
            "lumiere": "ombre",
            "groupe": "B",
            "arrosage": "frais",
            "saisonnalite": "croissance",
        },
        headers=HEADERS,
    )
    assert response.status_code == 422
    assert path.read_text(encoding="utf-8") == before


def test_create_rejects_unknown_piece(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    response = client.post(
        "/inventory/plants",
        json={
            "nom": "Fougere",
            "espece": "Nephrolepis exaltata",
            "piece": "climate.balcon_invente",  # SPEC fait loi
            "exigences": {},
            "lumiere": "ombre",
            "groupe": "B",
            "arrosage": "frais",
            "saisonnalite": "croissance",
        },
        headers=HEADERS,
    )
    assert response.status_code == 422
    assert "piece" in response.json()["detail"]


def test_update_keeps_id_and_rewrites(harness):
    store, path, client = harness
    _seed_snapshots(store)
    response = client.put(
        "/inventory/plants/grand_pothos",
        json={
            "nom": "Grand Pothos",
            "espece": "Epipremnum aureum",
            "piece": "climate.salon",
            "exigences": {"froid": 12, "chaud": 30, "air_sec": 40, "air_humide": 60},
            "lumiere": "moyen",
            "groupe": "A",
            "arrosage": "signal sec sur 3 cm",
            "saisonnalite": "repos hivernal",
        },
        headers=HEADERS,
    )
    assert response.status_code == 200
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    pothos = next(p for p in raw["plants"] if p["id"] == "grand_pothos")
    assert pothos["arrosage"] == "signal sec sur 3 cm"
    assert pothos["exigences"]["froid"] == 12


def test_update_404_unknown(harness):
    _store, _path, client = harness
    response = client.put(
        "/inventory/plants/absent",
        json={
            "nom": "x",
            "espece": "x",
            "piece": "climate.salon",
            "exigences": {},
            "lumiere": "x",
            "groupe": "A",
            "arrosage": "x",
            "saisonnalite": "x",
        },
        headers=HEADERS,
    )
    assert response.status_code == 404


def test_delete_removes_but_never_touches_history(harness):
    store, path, client = harness
    _seed_snapshots(store)
    store.create_declaration(
        plante="Grand Pothos", type_="arrosage", date_declaree="2026-01-10T08:00:00+00:00"
    )
    response = client.delete("/inventory/plants/grand_pothos", headers=HEADERS)
    assert response.status_code == 204
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert [p["id"] for p in raw["plants"]] == ["plante_zz"]
    # The declaration survives: the history is a truth (PRD F3).
    assert store.count_declarations_for("Grand Pothos") == 1


def test_delete_refuses_to_empty_the_inventory(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    client.delete("/inventory/plants/grand_pothos", headers=HEADERS)
    response = client.delete("/inventory/plants/plante_zz", headers=HEADERS)
    assert response.status_code == 422


def test_activity_lists_sources_and_merged_entries(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree="2026-01-14T08:00:00+00:00",
    )
    store.create_sollicitation(
        type_="recap",
        plante=None,
        cle="recap:2026-02",
        texte="Recap hebdomadaire.",
        envoyee_le="2026-01-15T09:00:00+00:00",
        actionnable=False,
    )
    body = client.get("/activity", headers=HEADERS).json()
    assert len(body["sources"]) == 5  # 4 climate + 1 weather (SPEC fait loi)
    assert body["dernier_polling"] == "2026-01-15T10:00:00+00:00"
    labels = [e["type"] for e in body["entrees"]]
    assert set(labels) == {"declaration", "sollicitation"}
    dates = [e["date"] for e in body["entrees"]]
    assert dates == sorted(dates, reverse=True)


def test_journal_stats_and_rating_flow(harness):
    store, _path, client = harness
    store.create_sollicitation(
        type_="alerte_etat",
        plante="Grand Pothos",
        cle="alerte_etat:grand_pothos",
        texte="Air sec au salon.",
        envoyee_le="2026-01-15T09:00:00+00:00",
        actionnable=True,
    )
    vide = client.get("/solicitations", headers=HEADERS).json()
    assert vide["stats"]["notees"] == 0
    assert vide["stats"]["part_pertinents"] is None
    assert vide["stats"]["proactives_ce_mois"] >= 0
    sid = vide["sollicitations"][0]["id"]
    rated = client.post(
        f"/solicitations/{sid}/rating", json={"pertinent": True}, headers=HEADERS
    )
    assert rated.status_code == 201
    lu = client.get("/solicitations", headers=HEADERS).json()
    assert lu["sollicitations"][0]["notation"]["pertinent"] is True
    assert lu["stats"]["notees"] == 1
    assert lu["stats"]["part_pertinents"] == 1.0
    # Re-rating inserts; the latest wins (append-only).
    client.post(f"/solicitations/{sid}/rating", json={"pertinent": False}, headers=HEADERS)
    lu = client.get("/solicitations", headers=HEADERS).json()
    assert lu["sollicitations"][0]["notation"]["pertinent"] is False
    assert lu["sollicitations"][0]["notation"]["note"] == "non_pertinent"
    assert lu["stats"]["part_pertinents"] == 0.0
    # The UI writes the Notations journal (ADR 0010), ratings stays frozen.
    with store._engine.connect() as connection:
        rows = connection.execute(
            text("SELECT cible, note, canal FROM notations ORDER BY id")
        ).all()
        ratings = connection.execute(text("SELECT COUNT(*) FROM ratings")).scalar()
    assert rows == [
        ("sollicitation", "pertinent", "ui"),
        ("sollicitation", "non_pertinent", "ui"),
    ]
    assert ratings == 0


def test_rating_404_on_unknown_sollicitation(harness):
    _store, _path, client = harness
    response = client.post("/solicitations/999/rating", json={"pertinent": True}, headers=HEADERS)
    assert response.status_code == 404


def test_alerts_mirror_mcp_consultation(harness):
    store, _path, client = harness
    _seed_snapshots(store)
    body = client.get("/alerts", headers=HEADERS).json()
    assert "plantes" in body
    for plante in body["plantes"]:
        assert plante["etats"]["ids"]


def test_activity_exposes_light_readings_as_numbers_only(harness):
    store, _path, client = harness
    now = datetime.now(UTC)
    store.create_light_reading(now - timedelta(hours=2), "naturelle", "above_horizon", 104.0, 61.0)
    store.create_light_reading(now - timedelta(hours=1), "sombre", "below_horizon", 31.0, 0.2)
    body = client.get("/activity", headers=HEADERS).json()
    lumiere = body["lumiere"]
    assert lumiere["dernier"]["lumiere"] == "sombre"
    assert lumiere["sur_24h"]["par_type"]["naturelle"] == 1
    assert lumiere["sur_24h"]["par_type"]["sombre"] == 1
    assert lumiere["sur_24h"]["luminance_moyenne_eclairee"] == 104.0


def test_activity_light_is_empty_before_any_reading(harness):
    _store, _path, client = harness
    body = client.get("/activity", headers=HEADERS).json()
    assert body["lumiere"]["dernier"] is None
    assert body["lumiere"]["sur_24h"]["releves"] == 0


def test_inventory_pieces_expose_their_own_room_thresholds(harness):
    """The form's "hérité" hint shows the ROOM resolution, never a plant's
    own species override (impeccable harden, 2026-11-29)."""
    store, _path, client = harness
    _seed_snapshots(store)
    thresholds = load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")
    body = client.get("/inventory", headers=HEADERS).json()
    for piece in body["pieces"]:
        room = thresholds.for_entity(piece["entity_id"])
        assert piece["seuils"] == {
            "air_sec": room.air_sec,
            "air_humide": room.air_humide,
            "froid": room.froid,
            "chaud": room.chaud,
        }


# --- Inventory as overrides of the Fiche espèce (ADR 0008, #21 PR A2) -----


def test_create_with_identity_only_takes_everything_from_the_fiche(harness):
    store, path, client = harness
    _seed_snapshots(store)
    response = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Monstera du salon", "espece": "Monstera deliciosa", "piece": "climate.salon"},
    )
    assert response.status_code == 201
    written = yaml.safe_load(path.read_text(encoding="utf-8"))["plants"][-1]
    assert set(written) == {"id", "nom", "espece", "piece"}  # no copy of the fiche
    plante = next(p for p in client.get("/inventory", headers=HEADERS).json()["plants"] if p["nom"] == "Monstera du salon")
    assert plante["groupe"] == "A"
    assert plante["lumiere"].startswith("Moyen à fort indirect")
    assert plante["a_documenter"] is False
    assert plante["exigences"]["froid"]["source"] == "espece"
    assert plante["fiche"]["espece"] == "Monstera deliciosa"
    assert plante["fiche"]["sources"]


def test_create_unknown_species_saves_an_ebauche(harness):
    store, path, client = harness
    _seed_snapshots(store)
    response = client.post(
        "/inventory/plants",
        headers=HEADERS,
        json={"nom": "Inconnue", "espece": "Planta inventa", "piece": "climate.salon"},
    )
    assert response.status_code == 201
    written = yaml.safe_load(path.read_text(encoding="utf-8"))["plants"][-1]
    assert written["a_documenter"] is True
    plante = next(p for p in client.get("/inventory", headers=HEADERS).json()["plants"] if p["nom"] == "Inconnue")
    assert plante["a_documenter"] is True
    assert plante["fiche"] is None
    assert plante["groupe"] is None
    assert plante["exigences"]["froid"]["source"] in ("piece", "defaut")


def test_edit_keeps_only_the_overrides(harness):
    store, path, client = harness
    _seed_snapshots(store)
    fiche = client.get("/inventory", headers=HEADERS).json()
    zz = next(p for p in fiche["plants"] if p["id"] == "plante_zz")
    # Re-send the effective values with one personal override.
    response = client.put(
        "/inventory/plants/plante_zz",
        headers=HEADERS,
        json={
            "nom": zz["nom"],
            "espece": zz["espece"],
            "piece": "climate.salon",
            "exigences": {"air_sec": 25, "froid": 14},
            "lumiere": "sur l'étagère du haut",
            "groupe": "C",
            "arrosage": zz["arrosage"],
            "saisonnalite": zz["saisonnalite"],
        },
    )
    assert response.status_code == 200
    written = next(p for p in yaml.safe_load(path.read_text(encoding="utf-8"))["plants"] if p["id"] == "plante_zz")
    assert written["lumiere"] == "sur l'étagère du haut"
    assert "groupe" not in written  # equal to the fiche: not stored
    assert written["exigences"] == {"froid": 14.0}  # air_sec 25 equals the fiche


# --- Photo analysis (issue #21 PR B): vision candidates x agent's memory --


def _photo_payload(data: bytes = b"\xff\xd8\xff\xe0synthetic", mime: str = "image/jpeg") -> dict:
    import base64

    return {"image": base64.b64encode(data).decode("ascii"), "mime": mime}


def test_photo_analysis_matches_candidates_to_fiches(harness, monkeypatch):
    from agentjardinier import app as app_module
    from agentjardinier.llm import Candidat, VisionResult

    seen: list[tuple[bytes, str]] = []

    def fake(image, mime, settings, **kwargs):
        seen.append((image, mime))
        return VisionResult(
            candidats=[
                Candidat("Epipremnum aureum 'Neon'", "Pothos", 0.92),
                Candidat("Planta inventa", None, 0.3),
            ],
            link="google:gemini-flash-lite-latest",
        )

    monkeypatch.setattr(app_module, "analyze_photo", fake)
    _store, _path, client = harness
    response = client.post("/inventory/photo-analysis", headers=HEADERS, json=_photo_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["maillon"] == "google:gemini-flash-lite-latest"
    assert seen == [(b"\xff\xd8\xff\xe0synthetic", "image/jpeg")]
    premier, second = body["candidats"]
    assert premier["espece"] == "Epipremnum aureum 'Neon'"
    assert premier["fiche"]["espece"] == "Epipremnum aureum"
    assert premier["fiche"]["groupe"] == "A"
    assert premier["fiche"]["sources"]
    assert second["fiche"] is None  # undocumented: the add is blocked or an Ébauche


def test_photo_analysis_rejects_bad_input(harness):
    _store, _path, client = harness
    assert client.post("/inventory/photo-analysis", json=_photo_payload()).status_code == 401
    bad_b64 = {"image": "%%%not-base64%%%", "mime": "image/jpeg"}
    assert client.post("/inventory/photo-analysis", headers=HEADERS, json=bad_b64).status_code == 422
    gif = _photo_payload(mime="image/gif")
    assert client.post("/inventory/photo-analysis", headers=HEADERS, json=gif).status_code == 422
    big = _photo_payload(data=b"\xff" * (4 * 1024 * 1024 + 1))
    assert client.post("/inventory/photo-analysis", headers=HEADERS, json=big).status_code == 413


def test_photo_analysis_down_is_a_clear_503(harness, monkeypatch):
    from agentjardinier import app as app_module
    from agentjardinier.llm import LlmError

    def down(image, mime, settings, **kwargs):
        raise LlmError("All vision links failed - google: HTTP 503")

    monkeypatch.setattr(app_module, "analyze_photo", down)
    _store, _path, client = harness
    response = client.post("/inventory/photo-analysis", headers=HEADERS, json=_photo_payload())
    assert response.status_code == 503
