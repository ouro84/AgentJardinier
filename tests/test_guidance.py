"""Seasonal guidance: open windows x the current inventory (#26)."""

from datetime import UTC, datetime
from pathlib import Path

from agentjardinier.alerts import pending_sollicitations
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parents[1]
NOVEMBRE = datetime(2026, 11, 19, 17, 0, tzinfo=UTC)
AVRIL = datetime(2026, 4, 8, 17, 0, tzinfo=UTC)
SEPTEMBRE = datetime(2027, 9, 10, 17, 0, tzinfo=UTC)


def _inventory() -> Inventory:
    return Inventory(
        [
            Plant(
                id="grand_pothos",
                nom="Grand Pothos",
                espece="Epipremnum aureum",
                piece="climate.salon",
                exigences=PlantRequirements(froid=13),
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
                exigences=PlantRequirements(froid=10),
                lumiere="vif indirect",
                groupe="C",
                arrosage="sec complet",
                saisonnalite="hiver sec",
            ),
        ]
    )


def _guidance(tmp_path, now: datetime) -> list:
    """Guidance dues for the fixture inventory at ``now`` (no silence applied)."""
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    store.save_cycle(
        now,
        [
            HaState(
                entity_id="climate.salon",
                state="idle",
                attributes={"current_temperature": 21.0, "current_humidity": 50},
            )
        ],
    )
    return [
        s
        for s in pending_sollicitations(
            _inventory(),
            load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
            load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
            store,
            now,
        )
        if s.type_ == "guidance"
    ]


def test_november_guides_the_repos_season_and_the_kalanchoe_note(tmp_path):
    guidance = _guidance(tmp_path, NOVEMBRE)
    cles = {s.cle for s in guidance}
    # Repos season: every inventory plant is guided once (per-year key).
    assert "guidance:grand_pothos:saison:repos:2026" in cles
    assert "guidance:kalanchoe:saison:repos:2026" in cles
    # Kalanchoe photoperiod note (verdict #26: documented species exception).
    assert "guidance:kalanchoe:note:2026" in cles
    # November action windows: rempotage/taille/engrais are closed, but the
    # pothos boutures all year (NC exception) - the one open action window.
    assert not any(
        ":rempotage:" in c or ":taille:" in c or ":engrais:" in c for c in cles
    )
    assert "guidance:grand_pothos:bouturage:2026" in cles
    assert not any(":bouturage:" in c for c in cles if "grand_pothos" not in c)
    kalanchoe = next(s for s in guidance if s.cle == "guidance:kalanchoe:saison:repos:2026")
    assert "quasi-sec jusqu'en mars" in kalanchoe.texte
    assert "Le signal prime" in kalanchoe.texte
    pothos = next(s for s in guidance if s.cle == "guidance:grand_pothos:saison:repos:2026")
    assert "arrosage espacé (tous les 14 jours)" in pothos.texte
    note = next(s for s in guidance if s.cle == "guidance:kalanchoe:note:2026")
    assert "14 h d'obscurité" in note.texte


def test_april_opens_the_action_windows(tmp_path):
    guidance = _guidance(tmp_path, AVRIL)
    cles = {s.cle for s in guidance}
    assert "guidance:kalanchoe:rempotage:2026" in cles
    # Pothos boutures all year (NC exception in calendar.yaml).
    assert "guidance:grand_pothos:bouturage:2026" in cles
    assert "guidance:grand_pothos:engrais:2026" in cles
    assert "guidance:grand_pothos:saison:croissance:2026" in cles
    assert not any("saison:repos" in c or "saison:transition" in c for c in cles)
    rempotage = next(s for s in guidance if s.cle == "guidance:kalanchoe:rempotage:2026")
    assert "fenêtre de rempotage ouverte (mars-mai)" in rempotage.texte
    bouturage = next(s for s in guidance if s.cle == "guidance:grand_pothos:bouturage:2026")
    assert "toute l'année" in bouturage.texte


def test_species_outside_the_inventory_are_never_guided(tmp_path):
    """Hedera has a September window: no inventory entry, no push (rule #9)."""
    guidance = _guidance(tmp_path, SEPTEMBRE)
    # Hedera's bouturage window ([8, 9]) is open in the DATA, but the
    # species is absent from the inventory: structurally never guided.
    assert all("Hedera" not in s.texte for s in guidance)
    # The September fixtures still guide the followed plants (croissance).
    cles = {s.cle for s in guidance}
    assert "guidance:grand_pothos:saison:croissance:2027" in cles
    assert "guidance:grand_pothos:bouturage:2027" in cles  # all-year exception
