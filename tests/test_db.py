"""SQLite store: Alembic schema, snapshots, purge, declarations (issue #7).

Zero network; databases live in pytest tmp_path.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa

from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def _state(entity_id: str, state: str, attributes: dict) -> HaState:
    return HaState(
        entity_id=entity_id,
        state=state,
        attributes=attributes,
        last_updated="2026-01-15T10:00:00.000000+00:00",
    )


def test_migrate_creates_schema_and_is_idempotent(tmp_path):
    store = _store(tmp_path)
    store.migrate()  # second run at head: no-op, no error
    with store._engine.connect() as connection:
        names = set(sa.inspect(connection).get_table_names())
    assert {"snapshots", "declarations"} <= names


def test_save_cycle_writes_rows_with_utc_iso_and_full_attributes(tmp_path):
    store = _store(tmp_path)
    states = [
        _state(
            "climate.salon",
            "heat",
            {"current_temperature": 21.4, "current_humidity": 48},
        ),
        _state("weather.forecast_maison", "cloudy", {"cloud_coverage": 60.0}),
    ]
    store.save_cycle(T0, states)
    latest = store.latest_per_entity()
    assert set(latest) == {"climate.salon", "weather.forecast_maison"}
    horodatage, state, attributes = latest["climate.salon"]
    assert horodatage == T0.isoformat()
    assert state == "heat"
    assert attributes == {"current_temperature": 21.4, "current_humidity": 48}
    json.dumps(attributes, ensure_ascii=False)  # stored text round-trips as JSON


def test_latest_per_entity_keeps_last_cycle(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "heat", {})])
    later = T0 + timedelta(hours=1)
    store.save_cycle(later, [_state("climate.salon", "idle", {"current_temperature": 20.0})])
    horodatage, state, attributes = store.latest_per_entity()["climate.salon"]
    assert horodatage == later.isoformat()
    assert state == "idle"
    assert attributes == {"current_temperature": 20.0}


def test_unavailable_state_is_stored_as_is(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "unavailable", {"friendly_name": "Salon"})])
    _horodatage, state, attributes = store.latest_per_entity()["climate.salon"]
    assert state == "unavailable"
    assert attributes == {"friendly_name": "Salon"}


def test_purge_before_removes_only_older_snapshots(tmp_path):
    store = _store(tmp_path)
    store.save_cycle(T0, [_state("climate.salon", "heat", {})])
    store.save_cycle(T0 + timedelta(hours=1), [_state("climate.salon", "idle", {})])
    removed = store.purge_before(T0 + timedelta(minutes=30))
    assert removed == 1
    horodatage, _state_value, _attributes = store.latest_per_entity()["climate.salon"]
    assert horodatage == (T0 + timedelta(hours=1)).isoformat()


def test_wal_mode_is_enabled(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        mode = connection.execute(sa.text("PRAGMA journal_mode")).scalar()
    assert mode == "wal"


def test_declaration_roundtrip_with_distinct_receipt_time(tmp_path):
    store = _store(tmp_path)
    declared = datetime(2026, 1, 15, 9, 30, tzinfo=UTC)
    declaration_id = store.create_declaration(
        "pothos", "arrosage", declared.isoformat(), note="Généreuse"
    )
    assert declaration_id >= 1
    with store._engine.connect() as connection:
        row = connection.execute(
            sa.text("SELECT plante, type, date_declaree, note, recu_le FROM declarations")
        ).one()
    plante, type_, date_declaree, note, recu_le = row
    assert plante == "pothos"
    assert type_ == "arrosage"
    assert date_declaree == declared.isoformat()
    assert note == "Généreuse"
    assert recu_le  # server receipt filled


def test_declaration_type_is_free_in_schema(tmp_path):
    store = _store(tmp_path)
    store.create_declaration("ficus", "arrosage", T0.isoformat())
    store.create_declaration("ficus", "type_nouveau_pas_encore_documente", T0.isoformat())
    with store._engine.connect() as connection:
        count = connection.execute(sa.text("SELECT COUNT(*) FROM declarations")).scalar()
    assert count == 2  # no enum constraint: extending costs no migration (PRD F3)


# --- Relevés lumière (M4, issue #20): append-only, never purged -----------


def test_migrate_creates_light_readings_table(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        names = set(sa.inspect(connection).get_table_names())
    assert "releves_lumiere" in names


def test_light_readings_round_trip_in_chronological_order(tmp_path):
    store = _store(tmp_path)
    store.create_light_reading(T0 + timedelta(hours=1), "sombre", "below_horizon", 40.2, 0.3)
    store.create_light_reading(T0, "naturelle", "above_horizon", 105.7, 61.7)
    rows = store.light_readings_since(T0 - timedelta(minutes=1))
    assert [row["lumiere"] for row in rows] == ["naturelle", "sombre"]
    assert rows[0] == {
        "horodatage": T0.isoformat(),
        "lumiere": "naturelle",
        "soleil": "above_horizon",
        "luminance": 105.7,
        "saturation": 61.7,
    }


def test_light_reading_without_frame_keeps_null_measures(tmp_path):
    store = _store(tmp_path)
    store.create_light_reading(T0, "indisponible", None, None, None)
    (row,) = store.light_readings_since(T0 - timedelta(minutes=1))
    assert row["luminance"] is None and row["soleil"] is None


def test_light_readings_since_excludes_older_rows(tmp_path):
    store = _store(tmp_path)
    store.create_light_reading(T0 - timedelta(days=2), "sombre", "below_horizon", 30.0, 0.0)
    store.create_light_reading(T0, "naturelle", "above_horizon", 100.0, 60.0)
    rows = store.light_readings_since(T0 - timedelta(days=1))
    assert [row["horodatage"] for row in rows] == [T0.isoformat()]


def test_snapshot_purge_keeps_light_readings(tmp_path):
    store = _store(tmp_path)
    store.create_light_reading(T0 - timedelta(days=400), "sombre", "below_horizon", 30.0, 0.0)
    store.purge_before(T0)
    assert len(store.light_readings_since(T0 - timedelta(days=500))) == 1


# --- Agent's sourced memory (ADR 0008, issue #21): append-only revisions ---


def test_migrate_seeds_the_25_species_fiches(tmp_path):
    store = _store(tmp_path)
    fiches = store.species_fiches()
    assert len(fiches) == 25
    pothos = next(f for f in fiches if f.espece == "Epipremnum aureum")
    assert pothos.auteur == "amorce"
    assert pothos.exigences["froid"] == 13.0
    assert pothos.sources


def test_species_revision_supersedes_without_erasing(tmp_path):
    store = _store(tmp_path)
    pothos = next(f for f in store.species_fiches() if f.espece == "Epipremnum aureum")
    store.create_species_revision(
        {
            "espece": "Epipremnum aureum",
            "rang": "espece",
            "noms_communs": list(pothos.noms_communs),
            "synonymes": [],
            "groupe": "A",
            "lumiere": pothos.lumiere,
            "arrosage": pothos.arrosage,
            "saisonnalite": pothos.saisonnalite,
            "exigences": {"froid": 12.0},
            "sources": list(pothos.urls),
        },
        auteur="arnaud",
        revise_le=T0,
    )
    fiches = store.species_fiches()
    assert len(fiches) == 25  # still one fiche per species
    latest = next(f for f in fiches if f.espece == "Epipremnum aureum")
    assert latest.auteur == "arnaud" and latest.exigences == {"froid": 12.0}
    with store._engine.connect() as connection:
        total = connection.execute(sa.text("SELECT COUNT(*) FROM connaissances_especes")).scalar()
    assert total == 26  # the seed revision is kept


def test_species_revision_without_source_is_refused(tmp_path):
    from agentjardinier.species import SpeciesError

    store = _store(tmp_path)
    with pytest.raises(SpeciesError):
        store.create_species_revision(
            {
                "espece": "Planta inventa",
                "rang": "espece",
                "noms_communs": ["Inventée"],
                "synonymes": [],
                "groupe": "A",
                "lumiere": "moyen",
                "arrosage": "sec",
                "saisonnalite": "repos",
                "exigences": {},
                "sources": [],
            },
            auteur="hermes",
            revise_le=T0,
        )
    assert len(store.species_fiches()) == 25


# --- Refusals (ADR 0009, issue #65): append-only, the refused revision stops being the truth ---


def _hermes_fiche(espece: str, froid: float) -> dict:
    source = {"extrait": "Keep above 12C.", "consulte_le": "2026-11-30", "verification": "verifiee"}
    return {
        "espece": espece,
        "rang": "espece",
        "noms_communs": ["Pépéromia"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen",
        "arrosage": "sec sur 2 cm",
        "saisonnalite": "repos",
        "exigences": {"froid": froid},
        "sources": [
            {**source, "url": "https://www.rhs.org.uk/a"},
            {**source, "url": "https://extension.umn.edu/b"},
        ],
    }


def _fiche_of(store, espece):
    return next((f for f in store.species_fiches() if f.espece == espece), None)


def test_species_fiches_expose_their_revision_id(tmp_path):
    store = _store(tmp_path)
    fiche = store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 12), "hermes", T0)
    assert fiche.revision_id is not None
    assert _fiche_of(store, "Peperomia obtusifolia").revision_id == fiche.revision_id


def test_refusing_a_created_fiche_brings_the_ebauche_back(tmp_path):
    store = _store(tmp_path)
    store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 12), "hermes", T0)
    current = store.refuse_species_fiche("Peperomia obtusifolia", "arrosage faux", "arnaud", T0)
    assert current is None
    assert _fiche_of(store, "Peperomia obtusifolia") is None
    with store._engine.connect() as connection:
        revisions = connection.execute(sa.text("SELECT COUNT(*) FROM connaissances_especes")).scalar()
    assert revisions == 26  # nothing erased


def test_refusing_a_revision_restores_the_previous_one(tmp_path):
    store = _store(tmp_path)
    store.create_species_revision(_hermes_fiche("Epipremnum aureum", 5), "hermes", T0)
    current = store.refuse_species_fiche("epipremnum aureum", "froid absurde", "arnaud", T0)
    assert current is not None and current.auteur == "amorce"
    assert _fiche_of(store, "Epipremnum aureum").exigences["froid"] == 13.0


def test_a_new_revision_after_a_refusal_is_the_truth(tmp_path):
    store = _store(tmp_path)
    store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 12), "hermes", T0)
    store.refuse_species_fiche("Peperomia obtusifolia", "seuil faux", "arnaud", T0)
    store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 10), "hermes", T0)
    assert _fiche_of(store, "Peperomia obtusifolia").exigences == {"froid": 10.0}


def test_refusing_without_fiche_or_motif_is_an_error(tmp_path):
    from agentjardinier.species import SpeciesError

    store = _store(tmp_path)
    with pytest.raises(SpeciesError, match="no fiche"):
        store.refuse_species_fiche("Planta inventa", "motif", "arnaud", T0)
    with pytest.raises(SpeciesError, match="motif"):
        store.refuse_species_fiche("Epipremnum aureum", "  ", "arnaud", T0)


def test_species_refusals_list_motifs_in_order(tmp_path):
    store = _store(tmp_path)
    first = store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 12), "hermes", T0)
    store.refuse_species_fiche("Peperomia obtusifolia", "seuil faux", "arnaud", T0)
    second = store.create_species_revision(_hermes_fiche("Peperomia obtusifolia", 10), "hermes", T0)
    store.refuse_species_fiche("Peperomia obtusifolia", "source morte", "arnaud", T0)
    refus = store.species_refusals()
    assert [(r.espece, r.revision_id, r.motif, r.auteur_revision) for r in refus] == [
        ("Peperomia obtusifolia", first.revision_id, "seuil faux", "hermes"),
        ("Peperomia obtusifolia", second.revision_id, "source morte", "hermes"),
    ]
