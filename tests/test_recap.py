"""Weekly recap: sections, conseil de la semaine, closing action (#25)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.llm import LlmError
from agentjardinier.recap import recap_payload
from agentjardinier.settings import load_settings
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.now(UTC)


def _inventory() -> Inventory:
    return Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(
                    froid=13, chaud=30, air_sec=40, air_humide=60
                ),
                lumiere="moyen",
                groupe="A",
                arrosage="sec sur 2-3 cm",
                saisonnalite="repos d'hiver",
            ),
            Plant(
                id="kalanchoe",
                nom="Kalanchoé",
                espece="Kalanchoe blossfeldiana",
                piece="climate.salon",
                exigences=PlantRequirements(froid=10, air_sec=25),
                lumiere="vif indirect",
                groupe="C",
                arrosage="sec complet",
                saisonnalite="hiver sec",
            ),
        ]
    )


class _Spy:
    def __init__(self, error: Exception | None = None) -> None:
        self.text = "Conseil de test : une seule action, datée du jour."
        self.link = "openrouter:test"
        self.error = error
        self.calls = 0

    def __call__(self, system, prompt, settings, *, transport=None):
        self.calls += 1
        if self.error is not None:
            raise self.error
        from agentjardinier.llm import LlmResult

        return LlmResult(text=self.text, link=self.link)


def _store(tmp_path, humidity: float = 35.0) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    store.save_cycle(
        NOW,
        [
            HaState(
                entity_id="climate.salon",
                state="idle",
                attributes={"current_temperature": 21.5, "current_humidity": humidity},
            ),
            HaState(
                entity_id="weather.forecast_maison",
                state="cloudy",
                attributes={"temperature": 12.3, "humidity": 82},
            ),
        ],
    )
    return store


def _payload(tmp_path, humidity: float = 35.0, **kwargs):
    store = kwargs.pop("store", None) or _store(tmp_path, humidity)
    settings = load_settings(env_file=None)
    return recap_payload(
        _inventory(),
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        store,
        NOW,
        settings,
        transport=None,
    ), store


def test_recap_sections_in_locked_order_and_closing_action(tmp_path, monkeypatch, clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "k1")
    clean_env.setenv("ZAI_API_KEY", "k2")
    clean_env.setenv("GOOGLE_API_KEY", "k3")
    spy = _Spy()
    monkeypatch.setattr("agentjardinier.llm.generate", spy)
    store = _store(tmp_path)
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(NOW - timedelta(days=40)).isoformat(),
    )
    payload, store = _payload(tmp_path, store=store)
    texte = payload["texte"]
    assert texte.startswith("Récap hebdo des plantes du ")
    # Locked section order (verdict #25), over the sections that exist:
    # the guidance section only exists when something is worth reading
    # (Arnaud, 2026-12-13).
    sections = [
        "Entretiens dus :",
        "Plantes hors zone :",
        "Guidance :",
        "La semaine :",
        "Conseil de la semaine :",
    ]
    positions = [texte.index(section) for section in sections if section in texte]
    assert positions == sorted(positions)
    # Opener: the retard + the missing declaration (verdict #25 demande).
    assert "arrosage en retard (40 jours" in texte
    assert "dernier arrosage inconnu => dis-le-moi" in texte
    # Week counts taken BEFORE the recap's own conseil call.
    assert "La semaine : 1 Déclaration(s) reçue(s), 0 Conseil(s) servi(s)." in texte
    # A real conseil call for the most concerning plant (S3).
    assert payload["conseil_inclus"] is True
    assert spy.calls == 1
    assert "Conseil de test" in texte
    # The deterministic closing action: the worst retard first.
    assert texte.index("Action de la semaine") > texte.index("Conseil de la semaine")
    assert (
        "Action de la semaine : Grand Pothos, arrosage en retard de 26 jour(s)"
        in texte
    )
    # The embedded Conseil is traced as the recap's, never as an asked one.
    assert [a["origine"] for a in store.recent_advice(limit=1)] == ["recap"]
    # Journaled for M5 (type recap, no silence window), actionable (S3).
    assert store.last_sollicitation_by_key(f"recap:{NOW.date().isoformat()}") is not None
    assert store.recent_sollicitations(limit=1)[0]["actionnable"] is True


def test_recap_counts_count_what_was_before_it(tmp_path, monkeypatch, clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "k1")
    clean_env.setenv("ZAI_API_KEY", "k2")
    clean_env.setenv("GOOGLE_API_KEY", "k3")
    spy = _Spy()
    monkeypatch.setattr("agentjardinier.llm.generate", spy)
    store = _store(tmp_path, humidity=50.0)  # no out-of-zone state
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(NOW - timedelta(days=3)).isoformat(),
    )
    payload, _ = _payload(tmp_path, store=store)
    # The recap's own conseil call is not counted in the week's numbers.
    assert "La semaine : 1 Déclaration(s) reçue(s), 0 Conseil(s) servi(s)." in payload["texte"]
    # Demandes-first action when nothing is late: ask for the missing one.
    assert (
        "Action de la semaine : dis-moi ton dernier arrosage (Kalanchoé), je le note."
        in payload["texte"]
    )


def test_cascade_failure_degrades_without_killing_the_recap(tmp_path, monkeypatch, clean_env):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "k1")
    clean_env.setenv("ZAI_API_KEY", "k2")
    clean_env.setenv("GOOGLE_API_KEY", "k3")
    spy = _Spy(error=LlmError("cascade LLM épuisée"))
    monkeypatch.setattr("agentjardinier.llm.generate", spy)
    payload, store = _payload(tmp_path)
    assert payload["conseil_inclus"] is False
    assert "cascade LLM épuisée" in payload["conseil_erreur"]
    assert "Conseil de la semaine : indisponible" in payload["texte"]
    # The recap still goes out and is still journaled (verdict #25).
    assert "Action de la semaine :" in payload["texte"]
    assert store.last_sollicitation_by_key(f"recap:{NOW.date().isoformat()}") is not None
    # Without its Conseil the recap does not count for S3 (ADR 0010).
    assert store.recent_sollicitations(limit=1)[0]["actionnable"] is False


def _env(clean_env, **extra):
    for key, value in {
        "HA_BASE_URL": "http://192.0.2.10:8123",
        "HA_TOKEN": "ha-token-value",
        "API_BEARER_TOKEN": "api-token-value",
        "OPENROUTER_API_KEY": "k1",
        "ZAI_API_KEY": "k2",
        "GOOGLE_API_KEY": "k3",
        **extra,
    }.items():
        clean_env.setenv(key, value)


def _push(store, n: int) -> None:
    for i in range(n):
        store.create_sollicitation(
            type_="alerte_etat",
            plante="Grand Pothos",
            cle=f"alerte_etat:{i}",
            texte="Air sec.",
            envoyee_le=(NOW - timedelta(hours=i + 1)).isoformat(),
            actionnable=True,
        )


def test_recap_reminds_the_items_to_rate_under_80_percent(tmp_path, monkeypatch, clean_env):
    _env(clean_env, EVALUATION_START=(NOW - timedelta(days=3)).date().isoformat())
    monkeypatch.setattr("agentjardinier.llm.generate", _Spy())
    store = _store(tmp_path)
    _push(store, 2)
    payload, _ = _payload(tmp_path, store=store)
    assert (
        "À noter : 2 message(s) attendent ta note (couverture 0 %, il en faut 80 %)"
        " => réponds-y sur Telegram ou passe par le Journal."
    ) in payload["texte"]


def test_recap_says_nothing_to_rate_when_coverage_is_enough(tmp_path, monkeypatch, clean_env):
    _env(clean_env, EVALUATION_START=(NOW - timedelta(days=3)).date().isoformat())
    monkeypatch.setattr("agentjardinier.llm.generate", _Spy())
    store = _store(tmp_path)
    _push(store, 1)
    store.create_notation("sollicitation", 1, "pertinent", None, "hermes", NOW.isoformat())
    payload, _ = _payload(tmp_path, store=store)
    assert "À noter" not in payload["texte"]


def test_recap_says_nothing_to_rate_before_the_period(tmp_path, monkeypatch, clean_env):
    _env(clean_env)
    monkeypatch.setattr("agentjardinier.llm.generate", _Spy())
    store = _store(tmp_path)
    _push(store, 2)
    payload, _ = _payload(tmp_path, store=store)
    assert "À noter" not in payload["texte"]


def _recap_at(tmp_path, monkeypatch, clean_env, now, humidity: float = 35.0):
    """A recap for a synthetic date: deterministic guidance content."""
    _env(clean_env)
    monkeypatch.setattr("agentjardinier.llm.generate", _Spy())
    store = _store(tmp_path, humidity)
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(now - timedelta(days=40)).isoformat(),
    )
    settings = load_settings(env_file=None)
    payload = recap_payload(
        _inventory(),
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        store,
        now,
        settings,
        transport=None,
    )
    return payload


def test_guidance_recap_drops_the_standing_review(tmp_path, monkeypatch, clean_env):
    # Mid-repos week (December): the season line and the open windows were
    # already said - no one-by-one review (Arnaud, 2026-12-13). The défauts
    # still open the recap.
    now = datetime(2026, 12, 13, tzinfo=UTC)
    payload = _recap_at(tmp_path, monkeypatch, clean_env, now)
    texte = payload["texte"]
    assert "Guidance :" not in texte
    assert "repos hivernal" not in texte
    assert "Entretiens dus :" in texte
    assert "arrosage en retard" in texte


def test_guidance_recap_keeps_the_season_shift_week(tmp_path, monkeypatch, clean_env):
    # First week of October: croissance -> transition happened during the
    # past week, that is worth one line per plant - and only that.
    now = datetime(2026, 10, 5, tzinfo=UTC)
    payload = _recap_at(tmp_path, monkeypatch, clean_env, now)
    texte = payload["texte"]
    assert "Guidance :" in texte
    assert "la croissance ralentit" in texte
    assert "repos hivernal" not in texte
    assert "fenêtre de" not in texte  # nothing opens within 14 days


def test_guidance_recap_announces_windows_opening_within_14_days(
    tmp_path, monkeypatch, clean_env
):
    # February 20: rempotage (mars-mai) and taille (mars-avril) open in
    # 9-10 days. Engrais (avril) and the Kalanchoé photoperiod note are not
    # close enough; the pothos bouturage window is open all year (already
    # said) and the repos line is not repeated.
    now = datetime(2026, 2, 20, tzinfo=UTC)
    payload = _recap_at(tmp_path, monkeypatch, clean_env, now)
    texte = payload["texte"]
    assert (
        "Grand Pothos : la fenêtre de rempotage approche (ouverture en mars)."
        in texte
    )
    assert (
        "Grand Pothos : la fenêtre de taille approche (ouverture en mars)."
        in texte
    )
    assert "fenêtre d'engrais" not in texte
    assert "photopériode" not in texte
    assert "repos hivernal" not in texte
