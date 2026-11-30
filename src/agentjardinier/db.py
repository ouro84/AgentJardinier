"""SQLite persistence (issue #7, arbitrage 4): snapshots + declarations.

- One row per (cycle, retained entity); ``horodatage`` = cycle time, UTC
  ISO8601 (lexicographic order == chronological order for UTC ISO strings).
- Attributes are stored as the full JSON text, exactly as received.
- Computed states are NOT stored: they are derived at read time from
  snapshots + the current thresholds (arbitrage 4) - this store keeps raw
  truth only.
- Alembic owns the schema; ``SqliteSnapshotStore.migrate()`` runs
  ``upgrade head`` at boot, failing clearly if the database is unreachable.
- SQLite runs in WAL with a busy timeout; one transaction per cycle.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from agentjardinier.ha_client import HaState
from dataclasses import dataclass, replace

from agentjardinier.species import (
    FicheEspece,
    SpeciesError,
    contenu_de,
    fiche_depuis_dict,
    normaliser,
)


class Base(DeclarativeBase):
    pass


class Snapshot(Base):
    __tablename__ = "snapshots"

    entity_id: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    horodatage: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    state: Mapped[str] = mapped_column(sa.Text)
    attributes: Mapped[str] = mapped_column(sa.Text)


class Declaration(Base):
    __tablename__ = "declarations"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    plante: Mapped[str] = mapped_column(sa.Text)
    # Free-form in schema (PRD F3): the five product types live in the API
    # documentation, not in a constraint.
    type: Mapped[str] = mapped_column(sa.Text)
    date_declaree: Mapped[str] = mapped_column(sa.Text)
    note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    recu_le: Mapped[str] = mapped_column(sa.Text)


class AdviceLog(Base):
    """Every generated Conseil (issue #11): material for M5 and F14 (M3)."""

    __tablename__ = "advice_log"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    # Nullable: a Conseil over the whole inventory has no single plant.
    plante: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    maillon: Mapped[str] = mapped_column(sa.Text)
    texte: Mapped[str] = mapped_column(sa.Text)
    horodatage: Mapped[str] = mapped_column(sa.Text)


class SollicitationLog(Base):
    """Every pushed Sollicitation (issue #14): silence windows + M5 journal.

    Append-only, like declarations and advice_log. The silence window of a
    dedup key (``cle``) is its latest ``envoyee_le``; the ``type``/``plante``
    columns keep the M5 journal readable per family (PRD F19).
    """

    __tablename__ = "sollicitations_log"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(sa.Text)
    # Nullable: global consignes (weather) have no single plant.
    plante: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    cle: Mapped[str] = mapped_column(sa.Text)
    texte: Mapped[str] = mapped_column(sa.Text)
    envoyee_le: Mapped[str] = mapped_column(sa.Text)


class Rating(Base):
    """One relevance note over a Sollicitation (M3, E7 - grilling Q8).

    Append-only: re-rating inserts; reads keep the latest row per
    ``sollicitation_id``. UI-only in M3, a Hermes channel would write the
    same table in M5.
    """

    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    sollicitation_id: Mapped[int] = mapped_column(sa.Integer, index=True)
    pertinent: Mapped[bool] = mapped_column(sa.Boolean)
    rated_at: Mapped[str] = mapped_column(sa.Text)


class LightReading(Base):
    """One Relevé lumière per polling cycle (M4, issue #20).

    Append-only, never purged: the knowledge base on the salon light. No
    image, only the category and the ROI measures (null without a frame).
    """

    __tablename__ = "releves_lumiere"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    horodatage: Mapped[str] = mapped_column(sa.Text, index=True)
    lumiere: Mapped[str] = mapped_column(sa.Text)
    soleil: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    luminance: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    saturation: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class SpeciesRevision(Base):
    """One Fiche espèce revision (ADR 0008, issue #21): append-only, the
    last appended revision per species is the truth; ``contenu`` is the fiche
    validated by ``agentjardinier.species``."""

    __tablename__ = "connaissances_especes"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    espece: Mapped[str] = mapped_column(sa.Text, index=True)
    contenu: Mapped[str] = mapped_column(sa.Text)
    auteur: Mapped[str] = mapped_column(sa.Text)
    revise_le: Mapped[str] = mapped_column(sa.Text)


class SpeciesRefusal(Base):
    """One refusal of a Fiche espèce revision (ADR 0009, issue #65):
    append-only; a refused revision stops being the truth, nothing is erased."""

    __tablename__ = "refus_fiches"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    revision_id: Mapped[int] = mapped_column(sa.Integer, index=True)
    espece: Mapped[str] = mapped_column(sa.Text, index=True)
    motif: Mapped[str] = mapped_column(sa.Text)
    auteur: Mapped[str] = mapped_column(sa.Text)
    refuse_le: Mapped[str] = mapped_column(sa.Text)


@dataclass(frozen=True)
class Refus:
    """A refusal as the gaps tool reads it (who wrote the refused revision)."""

    espece: str
    revision_id: int
    motif: str
    auteur: str
    refuse_le: str
    auteur_revision: str


def _utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


# Repository root: alembic.ini + migrations/ live there (/app in the container).
_REPO_ROOT = Path(__file__).resolve().parents[2]


class SqliteSnapshotStore:
    """SnapshotStore implementation + declaration writes consumed by #8."""

    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self._engine = sa.create_engine(
            f"sqlite:///{database_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        sa.event.listen(self._engine, "connect", SqliteSnapshotStore._sqlite_pragmas)
        self._session_factory = sessionmaker(self._engine)

    @staticmethod
    def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    def migrate(self) -> None:
        """Bring the schema to head; idempotent, clear failure on error."""
        cfg = Config(_REPO_ROOT / "alembic.ini")
        cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
        cfg.set_main_option(
            "sqlalchemy.url", f"sqlite:///{self._database_path.as_posix()}"
        )
        command.upgrade(cfg, "head")

    def save_cycle(self, cycle_at: datetime, states: Sequence[HaState]) -> None:
        horodatage = _utc_iso(cycle_at)
        with self._session_factory() as session, session.begin():
            for state in states:
                session.merge(
                    Snapshot(
                        entity_id=state.entity_id,
                        horodatage=horodatage,
                        state=state.state,
                        attributes=json.dumps(state.attributes, ensure_ascii=False),
                    )
                )

    def purge_before(self, cutoff: datetime) -> int:
        cutoff_iso = _utc_iso(cutoff)
        with self._session_factory() as session, session.begin():
            result = session.execute(
                sa.delete(Snapshot).where(Snapshot.horodatage < cutoff_iso)
            )
            return int(result.rowcount or 0)

    def create_declaration(
        self,
        plante: str,
        type_: str,
        date_declaree: str,
        note: str | None = None,
        recu_le: str | None = None,
    ) -> int:
        """Persist a Declaration; there is no deletion, ever (PRD F3)."""
        with self._session_factory() as session, session.begin():
            declaration = Declaration(
                plante=plante,
                type=type_,
                date_declaree=date_declaree,
                note=note,
                recu_le=recu_le or _utc_iso(datetime.now(UTC)),
            )
            session.add(declaration)
            session.flush()
            return int(declaration.id)

    def latest_per_entity(self) -> dict[str, tuple[str, str, dict[str, Any]]]:
        """Latest snapshot per entity: {entity_id: (horodatage, state, attributes)}.

        Read surface for the rules (#6): derived states are computed from
        these rows, never stored.
        """
        latest: dict[str, Snapshot] = {}
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(Snapshot).order_by(Snapshot.horodatage)
            ).scalars()
            for row in rows:  # ascending horodatage: last write wins per entity
                latest[row.entity_id] = row
        return {
            entity_id: (row.horodatage, row.state, json.loads(row.attributes))
            for entity_id, row in latest.items()
        }

    def last_declaration_per_type(self, plante: str) -> dict[str, tuple[str, str | None]]:
        """{type: (date_declaree, note)} - the latest declaration of each type.

        Canonical matching on the plant label (issue #9): declarations
        written before canonicalization simply never match, which is the
        tolerated behavior (stored as declared).
        """
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(Declaration).where(Declaration.plante == plante)
            ).scalars()
            latest: dict[str, Declaration] = {}
            for row in rows:
                current = latest.get(row.type)
                # ISO8601 strings: lexicographic order == chronological.
                if current is None or row.date_declaree > current.date_declaree:
                    latest[row.type] = row
        return {
            row.type: (row.date_declaree, row.note) for row in latest.values()
        }

    def recent_declarations(
        self, plante: str | None = None, limit: int = 20
    ) -> list[dict[str, Any]]:
        """The most recent declarations, optionally for one plant (#12)."""
        with self._session_factory() as session:
            query = sa.select(Declaration).order_by(Declaration.id.desc())
            if plante is not None:
                query = query.where(Declaration.plante == plante)
            rows = session.execute(query.limit(limit)).scalars()
            return [
                {
                    "id": row.id,
                    "plante": row.plante,
                    "type": row.type,
                    "date_declaree": row.date_declaree,
                    "note": row.note,
                    "recu_le": row.recu_le,
                }
                for row in rows
            ]

    def create_advice(
        self, plante: str | None, maillon: str, texte: str, horodatage: str
    ) -> int:
        """Persist a generated Conseil; there is no deletion, ever."""
        with self._session_factory() as session, session.begin():
            row = AdviceLog(
                plante=plante,
                maillon=maillon,
                texte=texte,
                horodatage=horodatage,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    def create_sollicitation(
        self,
        type_: str,
        plante: str | None,
        cle: str,
        texte: str,
        envoyee_le: str,
    ) -> int:
        """Persist one pushed Sollicitation; there is no deletion, ever (#14)."""
        with self._session_factory() as session, session.begin():
            row = SollicitationLog(
                type=type_,
                plante=plante,
                cle=cle,
                texte=texte,
                envoyee_le=envoyee_le,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    def last_sollicitation_by_key(self, cle: str) -> str | None:
        """Latest ``envoyee_le`` for a dedup key: the silence window anchor.

        ISO8601 strings compare chronologically (same convention as the
        declaration lookups); no deletion exists to break the ordering.
        """
        with self._session_factory() as session:
            row = session.execute(
                sa.select(SollicitationLog)
                .where(SollicitationLog.cle == cle)
                .order_by(SollicitationLog.id.desc())
                .limit(1)
            ).scalar_one_or_none()
            return row.envoyee_le if row is not None else None

    def count_declarations_since(self, cutoff: str) -> int:
        """Declarations received on/after the cutoff ISO instant (#25 recap)."""
        with self._session_factory() as session:
            return int(
                session.execute(
                    sa.select(sa.func.count())
                    .select_from(Declaration)
                    .where(Declaration.recu_le >= cutoff)
                ).scalar_one()
            )

    def count_advice_since(self, cutoff: str) -> int:
        """Conseils generated on/after the cutoff ISO instant (#25 recap)."""
        with self._session_factory() as session:
            return int(
                session.execute(
                    sa.select(sa.func.count())
                    .select_from(AdviceLog)
                    .where(AdviceLog.horodatage >= cutoff)
                ).scalar_one()
            )

    def count_declarations_for(self, plante: str) -> int:
        """All declarations ever stored for one canonical plant name (M3 fiche)."""
        with self._session_factory() as session:
            return int(
                session.execute(
                    sa.select(sa.func.count())
                    .select_from(Declaration)
                    .where(Declaration.plante == plante)
                ).scalar_one()
            )

    def count_advice_for(self, plante: str) -> int:
        """All Conseils ever stored for one canonical plant name (M3 fiche)."""
        with self._session_factory() as session:
            return int(
                session.execute(
                    sa.select(sa.func.count())
                    .select_from(AdviceLog)
                    .where(AdviceLog.plante == plante)
                ).scalar_one()
            )

    def recent_advice(
        self, plante: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        """The most recent Conseils, optionally for one plant (M3 fiche/E6)."""
        with self._session_factory() as session:
            query = sa.select(AdviceLog).order_by(AdviceLog.id.desc())
            if plante is not None:
                query = query.where(AdviceLog.plante == plante)
            rows = session.execute(query.limit(limit)).scalars()
            return [
                {
                    "id": row.id,
                    "plante": row.plante,
                    "maillon": row.maillon,
                    "texte": row.texte,
                    "horodatage": row.horodatage,
                }
                for row in rows
            ]

    def latest_advice(self, plante: str) -> dict[str, Any] | None:
        """The plant's latest Conseil: the phylactère material (M3 E2/E3)."""
        with self._session_factory() as session:
            row = session.execute(
                sa.select(AdviceLog)
                .where(AdviceLog.plante == plante)
                .order_by(AdviceLog.id.desc())
                .limit(1)
            ).scalar_one_or_none()
            if row is None:
                return None
            return {
                "id": row.id,
                "plante": row.plante,
                "maillon": row.maillon,
                "texte": row.texte,
                "horodatage": row.horodatage,
            }

    def recent_sollicitations(self, limit: int = 50) -> list[dict[str, Any]]:
        """The most recent pushed Sollicitations (M3 E6/E7)."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(SollicitationLog)
                .order_by(SollicitationLog.id.desc())
                .limit(limit)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "type": row.type,
                    "plante": row.plante,
                    "cle": row.cle,
                    "texte": row.texte,
                    "envoyee_le": row.envoyee_le,
                }
                for row in rows
            ]

    def create_light_reading(
        self,
        horodatage: datetime,
        lumiere: str,
        soleil: str | None,
        luminance: float | None,
        saturation: float | None,
    ) -> None:
        """Persist one Relevé lumière; never purged (grilling M4)."""
        with self._session_factory() as session, session.begin():
            session.add(
                LightReading(
                    horodatage=_utc_iso(horodatage),
                    lumiere=lumiere,
                    soleil=soleil,
                    luminance=luminance,
                    saturation=saturation,
                )
            )

    def light_readings_since(self, cutoff: datetime) -> list[dict[str, Any]]:
        """Relevés lumière at or after ``cutoff``, chronological."""
        with self._session_factory() as session:
            rows = session.scalars(
                sa.select(LightReading)
                .where(LightReading.horodatage >= _utc_iso(cutoff))
                .order_by(LightReading.horodatage, LightReading.id)
            ).all()
            return [
                {
                    "horodatage": row.horodatage,
                    "lumiere": row.lumiere,
                    "soleil": row.soleil,
                    "luminance": row.luminance,
                    "saturation": row.saturation,
                }
                for row in rows
            ]

    def species_fiches(self) -> list[FicheEspece]:
        """The agent's memory: the latest non-refused revision of every species."""
        with self._session_factory() as session:
            return list(self._current_revisions(session).values())

    @staticmethod
    def _current_revisions(session: Any) -> dict[str, FicheEspece]:
        refused = set(session.scalars(sa.select(SpeciesRefusal.revision_id)).all())
        rows = session.scalars(sa.select(SpeciesRevision).order_by(SpeciesRevision.id)).all()
        latest: dict[str, SpeciesRevision] = {}
        # Insertion order, not revise_le: the last appended revision wins
        # (a seed dated by its sources' consultation stays superseded);
        # a refused revision is skipped, the one before it comes back.
        for row in rows:
            if row.id not in refused:
                latest[normaliser(row.espece)] = row
        return {
            cle: replace(
                fiche_depuis_dict(json.loads(row.contenu), row.auteur, row.revise_le),
                revision_id=row.id,
            )
            for cle, row in latest.items()
        }

    def refuse_species_fiche(
        self, espece: str, motif: str, auteur: str, refuse_le: datetime
    ) -> FicheEspece | None:
        """Refuse the current revision of a species (ADR 0009); returns the
        fiche that is the truth afterwards, None when the species is back to
        an Ébauche. SpeciesError if there is no fiche or no motif."""
        if not motif.strip():
            raise SpeciesError("a refusal needs a motif")
        cle = normaliser(espece)
        with self._session_factory() as session, session.begin():
            courante = self._current_revisions(session).get(cle)
            if courante is None or courante.revision_id is None:
                raise SpeciesError(f"no fiche to refuse for {espece!r}")
            session.add(
                SpeciesRefusal(
                    revision_id=courante.revision_id,
                    espece=courante.espece,
                    motif=motif.strip(),
                    auteur=auteur,
                    refuse_le=_utc_iso(refuse_le),
                )
            )
            session.flush()
            return self._current_revisions(session).get(cle)

    def species_refusals(self) -> list[Refus]:
        """Every refusal, oldest first, with the author of the refused revision."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(SpeciesRefusal, SpeciesRevision.auteur)
                .join(SpeciesRevision, SpeciesRevision.id == SpeciesRefusal.revision_id)
                .order_by(SpeciesRefusal.id)
            ).all()
            return [
                Refus(
                    espece=refus.espece,
                    revision_id=refus.revision_id,
                    motif=refus.motif,
                    auteur=refus.auteur,
                    refuse_le=refus.refuse_le,
                    auteur_revision=auteur_revision,
                )
                for refus, auteur_revision in rows
            ]

    def create_species_revision(
        self, brut: dict[str, Any], auteur: str, revise_le: datetime
    ) -> FicheEspece:
        """Append one validated revision; SpeciesError if the fiche is not
        sourced or breaks the contract (nothing is written then)."""
        horodatage = _utc_iso(revise_le)
        fiche = fiche_depuis_dict(brut, auteur, horodatage)
        with self._session_factory() as session, session.begin():
            row = SpeciesRevision(
                espece=fiche.espece,
                contenu=json.dumps(contenu_de(fiche), ensure_ascii=False),
                auteur=auteur,
                revise_le=horodatage,
            )
            session.add(row)
            session.flush()
            return replace(fiche, revision_id=int(row.id))

    def create_rating(self, sollicitation_id: int, pertinent: bool, rated_at: str) -> int:
        """Append one relevance note; no update, no deletion (E7, grilling Q8)."""
        with self._session_factory() as session, session.begin():
            row = Rating(
                sollicitation_id=sollicitation_id,
                pertinent=pertinent,
                rated_at=rated_at,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    def sollicitation_exists(self, sollicitation_id: int) -> bool:
        """Existence check for the rating endpoint (404 on unknown ids)."""
        with self._session_factory() as session:
            return (
                session.execute(
                    sa.select(SollicitationLog.id).where(
                        SollicitationLog.id == sollicitation_id
                    )
                ).scalar_one_or_none()
                is not None
            )

    def latest_ratings(
        self, sollicitation_ids: list[int]
    ) -> dict[int, tuple[bool, str]]:
        """Latest rating per Sollicitation id, newest row wins (E7)."""
        if not sollicitation_ids:
            return {}
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(Rating)
                .where(Rating.sollicitation_id.in_(sollicitation_ids))
                .order_by(Rating.id)
            ).scalars()
            latest: dict[int, Rating] = {}
            for row in rows:
                latest[row.sollicitation_id] = row
            return {
                sid: (row.pertinent, row.rated_at) for sid, row in latest.items()
            }
