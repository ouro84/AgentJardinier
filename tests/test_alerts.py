"""Pending Sollicitations: builders, silence windows, journal (issue #14)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text

from agentjardinier.alerts import pending_payload, pending_sollicitations
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 19, 17, 0, tzinfo=UTC)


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


def _thresholds():
    return load_thresholds(REPO_ROOT / "config" / "thresholds.yaml")


def _calendar():
    return load_calendar(REPO_ROOT / "config" / "calendar.yaml")


def _fixture_attributes(name: str) -> dict:
    fixture = json.loads(
        (REPO_ROOT / "tests" / "fixtures" / f"{name}.json").read_text(encoding="utf-8")
    )
    return fixture["attributes"]


def _store(tmp_path, weather_attributes) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    store.save_cycle(
        NOW,
        [
            HaState(
                entity_id="climate.salon",
                state="idle",
                attributes={"current_temperature": 21.5, "current_humidity": 35},
            ),
            HaState(
                entity_id="weather.forecast_maison",
                state="snowy",
                attributes=weather_attributes,
            ),
        ],
    )
    return store


def test_pending_content_states_retards_and_frost(tmp_path):
    store = _store(tmp_path, _fixture_attributes("weather_gel"))
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(NOW - timedelta(days=40)).isoformat(),
    )
    dues = pending_sollicitations(
        _inventory(), _thresholds(), _calendar(), store, NOW
    )
    by_cle = {s.cle: s for s in dues}
    assert {s.type_ for s in dues} == {
        "alerte_etat",
        "retard",
        "consigne_meteo",
        "guidance",
    }
    # States: 35 % HR is dry for the pothos (seuil 40), fine for the
    # kalanchoe (seuil 25) - resolved thresholds (species > room > defaults).
    etat = by_cle["alerte_etat:grand_pothos"]
    assert etat.plante == "Grand Pothos"
    assert "air sec au Salon (35 % HR relevés, seuil 40 %)" in etat.texte
    assert "coupelle de galets" in etat.texte
    # Retards: 40 days beats the group A repos frequency (14). The
    # kalanchoe has no declaration: demande for the recap, never a retard.
    retard = by_cle["retard:grand_pothos:arrosage"]
    assert retard.plante == "Grand Pothos"
    assert "arrosage en retard (40 jours" in retard.texte
    assert "tous les 14 jours" in retard.texte
    assert "Le signal prime" in retard.texte
    # Frost on the current reading: one global consigne naming only the
    # sensitive plant (kalanchoe floor 10; the pothos floor 13 is out).
    meteo = by_cle["consigne_meteo:gel"]
    assert meteo.plante is None
    assert "Gel dehors (-2,4 °C relevés" in meteo.texte
    assert "Kalanchoé" in meteo.texte
    assert "Grand Pothos" not in meteo.texte
    # November guidance (verdict #26): the repos season entry for both
    # plants + the kalanchoe photoperiod note.
    assert "guidance:grand_pothos:saison:repos:2026" in by_cle
    assert "guidance:kalanchoe:saison:repos:2026" in by_cle
    assert "guidance:kalanchoe:note:2026" in by_cle


def test_payload_records_then_silences_per_duration(tmp_path):
    store = _store(tmp_path, _fixture_attributes("weather_gel"))
    store.create_declaration(
        plante="Grand Pothos",
        type_="arrosage",
        date_declaree=(NOW - timedelta(days=40)).isoformat(),
    )
    inventory, thresholds, calendar = _inventory(), _thresholds(), _calendar()
    first = pending_payload(inventory, thresholds, calendar, store, NOW)
    # States + retard + frost consigne + guidance: repos season (2 plants),
    # the pothos all-year bouturage window, the kalanchoe photoperiod note.
    assert len(first["sollicitations"]) == 7
    assert first["note"].startswith("relaye chaque Sollicitation")
    assert store.last_sollicitation_by_key("alerte_etat:grand_pothos") is not None
    # One hour later: every fired window still runs, nothing to push.
    second = pending_payload(
        inventory, thresholds, calendar, store, NOW + timedelta(hours=1)
    )
    assert second["sollicitations"] == []
    # 73 hours later: states (72 h) and weather (24 h) are out of silence,
    # the retard (7 days - the recap carries it weekly) still is, and the
    # guidance keys stay "already told" (once per key, verdict #26).
    third = pending_payload(
        inventory, thresholds, calendar, store, NOW + timedelta(hours=73)
    )
    types = {s["type"] for s in third["sollicitations"]}
    assert types == {"alerte_etat", "consigne_meteo"}
    # Append-only journal: seven pushes on the first call, then two more.
    with store._engine.connect() as connection:
        count = connection.execute(
            text("SELECT COUNT(*) FROM sollicitations_log")
        ).scalar_one()
        actionnables = connection.execute(
            text("SELECT DISTINCT actionnable FROM sollicitations_log")
        ).scalars().all()
    assert count == 9
    # Every pushed family here carries an action (ADR 0010, S3).
    assert actionnables == [1]


def test_no_snapshot_means_no_pending(tmp_path):
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    assert (
        pending_sollicitations(_inventory(), _thresholds(), _calendar(), store, NOW)
        == []
    )


def test_canicule_consigne_and_missing_temperature(tmp_path):
    inventory, thresholds, calendar = _inventory(), _thresholds(), _calendar()
    store = _store(tmp_path, _fixture_attributes("weather_canicule"))
    meteo = [
        s
        for s in pending_sollicitations(inventory, thresholds, calendar, store, NOW)
        if s.type_ == "consigne_meteo"
    ]
    assert len(meteo) == 1
    assert meteo[0].cle == "consigne_meteo:canicule"
    assert "Canicule (34,1 °C relevés" in meteo[0].texte
    assert "Le signal prime" in meteo[0].texte
    # No temperature attribute: no invented consigne (SPEC fait loi).
    store2 = _store(tmp_path / "dry", {"humidity": 60})
    assert [
        s
        for s in pending_sollicitations(inventory, thresholds, calendar, store2, NOW)
        if s.type_ == "consigne_meteo"
    ] == []


def test_weather_consigne_thresholds_come_from_data(tmp_path):
    from dataclasses import replace

    from agentjardinier.thresholds import MeteoThresholds

    # 3 deg C is no frost with the shipped 0 deg C, it is with a 5 deg C data gel.
    store = _store(tmp_path, {"temperature": 3.0, "humidity": 80})
    shipped = _thresholds()
    raised = replace(shipped, meteo=MeteoThresholds(gel=5.0, canicule=32.0))

    def meteo(thresholds):
        return [
            s.cle
            for s in pending_sollicitations(_inventory(), thresholds, _calendar(), store, NOW)
            if s.type_ == "consigne_meteo"
        ]

    assert meteo(shipped) == []
    assert meteo(raised) == ["consigne_meteo:gel"]
