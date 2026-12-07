"""Avis de l'expert, deterministic core (issue #110, PR 2).

Zero network: no model is reachable from this module. Databases live in
pytest tmp_path.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa

from agentjardinier import avis
from agentjardinier.calendar import load_calendar
from agentjardinier.db import SqliteSnapshotStore
from agentjardinier.ha_client import HaState
from agentjardinier.inventory import Inventory, Plant, PlantRequirements
from agentjardinier.species import fiche_depuis_dict
from agentjardinier.thresholds import load_thresholds

REPO_ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)

POTHOS = fiche_depuis_dict(
    {
        "espece": "Epipremnum aureum",
        "rang": "espece",
        "noms_communs": ["Pothos"],
        "synonymes": [],
        "groupe": "A",
        "lumiere": "moyen, faible toléré",
        "arrosage": "sec sur 2-3 cm",
        "saisonnalite": "repos d'hiver",
        "exigences": {"froid": 13, "air_sec": 40},
        "sources": ["https://plants.ces.ncsu.edu/plants/epipremnum-aureum/"],
    },
    auteur="amorce",
    revise_le="2026-11-18T00:00:00+00:00",
)


def _store(tmp_path: Path) -> SqliteSnapshotStore:
    store = SqliteSnapshotStore(tmp_path / "agentjardinier.db")
    store.migrate()
    return store


def _avis(store, *, fil="f1", plante="Grand Pothos", statut=avis.STATUT_AVIS, cree_le=NOW, **extra):
    fields = dict(
        fil=fil,
        plante=plante,
        question="Des taches brunes, c'est grave ?",
        statut=statut,
        texte="Avis de test.",
        observations=None,
        certitude=None,
        photo_lue=False,
        maillon_vision=None,
        maillon_texte="zai:glm-4.7-flash",
        canal=avis.CANAL_UI,
        cree_le=cree_le.isoformat(),
    )
    fields.update(extra)
    return store.create_avis(**fields)


# --- storage -----------------------------------------------------------------


def test_the_table_exists_and_holds_no_image_column(tmp_path):
    store = _store(tmp_path)
    with store._engine.connect() as connection:
        columns = {c["name"] for c in sa.inspect(connection).get_columns("avis_expert")}
    assert columns == {
        "id", "fil", "plante", "question", "statut", "texte", "observations",
        "certitude", "photo_lue", "maillon_vision", "maillon_texte", "canal", "cree_le",
    }  # fmt: skip


def test_a_thread_comes_back_oldest_first_with_its_observations(tmp_path):
    store = _store(tmp_path)
    observations = [{"signe": "taches brunes", "zone": "feuilles", "certitude": "net"}]
    _avis(store, texte="premier", observations=observations, certitude="net", photo_lue=True)
    _avis(store, texte="second", cree_le=NOW + timedelta(minutes=1))
    _avis(store, fil="autre", texte="ailleurs")
    thread = store.avis_du_fil("f1")
    assert [e["texte"] for e in thread] == ["premier", "second"]
    assert thread[0]["observations"] == observations
    assert thread[0]["photo_lue"] is True
    assert thread[1]["observations"] is None


def test_the_ceiling_counts_only_model_served_avis_of_the_last_24_hours(tmp_path):
    store = _store(tmp_path)
    for _ in range(3):
        _avis(store)
    _avis(store, statut=avis.STATUT_ORIENTE)
    _avis(store, cree_le=NOW - timedelta(hours=25))
    cutoff = (NOW - timedelta(hours=24)).isoformat()
    assert store.count_avis_since(cutoff, avis.STATUT_AVIS) == 3
    assert store.count_avis_since(cutoff) == 4


# --- ceiling and threads -----------------------------------------------------


def test_the_ceiling_is_reached_at_ten_avis(tmp_path):
    store = _store(tmp_path)
    for _ in range(avis.PLAFOND_QUOTIDIEN - 1):
        _avis(store, cree_le=NOW - timedelta(hours=1))
    assert avis.plafond_atteint(store, NOW) is False
    _avis(store, cree_le=NOW - timedelta(hours=1))
    assert avis.plafond_atteint(store, NOW) is True


def test_an_old_avis_leaves_the_window(tmp_path):
    store = _store(tmp_path)
    for _ in range(avis.PLAFOND_QUOTIDIEN):
        _avis(store, cree_le=NOW - timedelta(hours=30))
    assert avis.plafond_atteint(store, NOW) is False


def test_a_thread_holds_five_exchanges_then_refuses_a_sixth():
    thread = [{"plante": "Grand Pothos"}] * (avis.MAX_ECHANGES_PAR_FIL - 1)
    avis.verifier_fil(thread, "Grand Pothos")  # the fifth is still allowed
    with pytest.raises(avis.AvisFilComplet):
        avis.verifier_fil(thread + [{"plante": "Grand Pothos"}], "Grand Pothos")


def test_a_thread_never_changes_plant():
    with pytest.raises(avis.AvisFilAutrePlante):
        avis.verifier_fil([{"plante": "Kalanchoé"}], "Grand Pothos")


def test_each_new_thread_gets_its_own_identifier():
    assert avis.nouveau_fil() != avis.nouveau_fil()


# --- grave-case guard --------------------------------------------------------


@pytest.mark.parametrize(
    "question",
    [
        "Mon chat a mangé une feuille du Croton",
        "Le chaton a léché les feuilles, c'est dangereux ?",
        "Est-ce que cette plante est toxique ?",
        "Mon bébé a mâché un morceau",
        "Les enfants peuvent la toucher ?",
        "Le chien a mordu la tige",
        "Il a avalé de la terre",
        "ÉNORME intoxication possible ?",
        "Est-ce qu'un lapin peut y goûter ?",
        "Mon cochon d'inde y a touché",
    ],
)
def test_grave_questions_are_caught(question):
    assert avis.est_cas_grave(question) is True


@pytest.mark.parametrize(
    "question",
    [
        "Des taches brunes sur le Croton, c'est grave ?",
        "Les feuilles jaunissent depuis une semaine",
        "J'ai fait un achat de terreau, je rempote quand ?",
        "Mon manguier perd ses feuilles",
        "Faut-il arroser plus souvent en hiver ?",
        "Une machine à fumée a noirci les feuilles",
    ],
)
def test_ordinary_questions_pass(question):
    assert avis.est_cas_grave(question) is False


def test_the_orientation_message_names_the_antipoison_centre_and_the_vet():
    assert "centre antipoison" in avis.MESSAGE_ORIENTATION
    assert "15" in avis.MESSAGE_ORIENTATION
    assert "vétérinaire" in avis.MESSAGE_ORIENTATION


# --- context -----------------------------------------------------------------


def _inventory(*plants, fiches=(POTHOS,)) -> Inventory:
    return Inventory(list(plants), fiches=list(fiches))


def _pothos() -> Plant:
    return Plant(
        id="grand_pothos",
        nom="Grand Pothos",
        espece="Epipremnum aureum",
        piece="climate.salon",
        exigences=PlantRequirements(),
        pot="pot terre cuite 21 cm",
        note="près de la fenêtre",
    )


def _context(store, inventory, plant, echanges=None) -> str:
    return avis.contexte_avis(
        plant,
        inventory,
        store,
        load_thresholds(REPO_ROOT / "config" / "thresholds.yaml"),
        load_calendar(REPO_ROOT / "config" / "calendar.yaml"),
        NOW,
        echanges,
    )


def _seed(store: SqliteSnapshotStore) -> None:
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
    store.create_declaration(
        plante="Grand Pothos", type_="arrosage", date_declaree=(NOW - timedelta(days=4)).isoformat()
    )
    store.create_declaration(
        plante="Grand Pothos", type_="taille", date_declaree=(NOW - timedelta(days=90)).isoformat()
    )
    store.create_advice(
        plante="Grand Pothos",
        maillon="zai:glm-4.7-flash",
        texte="Arrose quand le substrat est sec sur 2-3 cm.",
        horodatage=(NOW - timedelta(days=2)).isoformat(),
        origine="demande",
        prompt="p",
        facteurs={},
    )


def test_the_context_carries_the_fiche_with_its_sources_and_the_inventory_gaps(tmp_path):
    store = _store(tmp_path)
    _seed(store)
    inventory = _inventory(_pothos())
    text = _context(store, inventory, inventory.get("grand_pothos"))
    assert "Aujourd'hui : 2026-12-07." in text
    assert "Fiche espèce « Epipremnum aureum »" in text
    assert "https://plants.ces.ncsu.edu/plants/epipremnum-aureum/" in text
    assert "pot terre cuite 21 cm" in text
    assert "près de la fenêtre" in text
    assert "21.5 °C" in text  # the room measures (States input)


def test_the_context_keeps_recent_declarations_and_past_conseils(tmp_path):
    store = _store(tmp_path)
    _seed(store)
    inventory = _inventory(_pothos())
    text = _context(store, inventory, inventory.get("grand_pothos"))
    assert "Déclarations des 30 derniers jours :" in text
    assert "arrosage" in text.split("Déclarations des 30 derniers jours :")[1]
    # The 90-day-old taille is outside the 30-day list (it stays in "dernières Déclarations").
    recent = text.split("Déclarations des 30 derniers jours :")[1].split("Conseils passés")[0]
    assert "taille" not in recent
    assert "Arrose quand le substrat est sec sur 2-3 cm." in text


def test_an_ebauche_gets_no_species_prescription(tmp_path):
    store = _store(tmp_path)
    _seed(store)
    ebauche = Plant(
        id="inconnue",
        nom="Inconnue",
        espece="Plantus ignotus",
        piece="climate.salon",
        exigences=PlantRequirements(),
        a_documenter=True,
    )
    inventory = _inventory(ebauche)
    text = _context(store, inventory, inventory.get("inconnue"))
    assert "Fiche espèce : AUCUNE" in text
    assert "Aucune prescription d'entretien propre à l'espèce" in text
    assert "Sources de la fiche" not in text


def test_the_context_replays_the_thread_including_the_observations_already_read(tmp_path):
    store = _store(tmp_path)
    inventory = _inventory(_pothos())
    echanges = [
        {
            "question": "Des taches brunes ?",
            "texte": "Elles semblent sèches.",
            "observations": [{"signe": "bords bruns secs", "zone": "feuilles", "certitude": "net"}],
        },
        {"question": "Et maintenant ?", "texte": "Rien de plus.", "observations": None},
    ]
    text = _context(store, inventory, inventory.get("grand_pothos"), echanges)
    assert "Échanges précédents de ce fil" in text
    assert "Question : Des taches brunes ?" in text
    assert "Observations lues sur la photo à cet échange : bords bruns secs" in text
    assert text.index("Des taches brunes ?") < text.index("Et maintenant ?")


def test_the_context_works_before_any_snapshot_exists(tmp_path):
    store = _store(tmp_path)
    inventory = _inventory(_pothos())
    text = _context(store, inventory, inventory.get("grand_pothos"))
    assert "aucune mesure ce cycle" in text
    assert "Déclarations des 30 derniers jours : aucune." in text
    assert "Conseils passés de la plante : aucun." in text
