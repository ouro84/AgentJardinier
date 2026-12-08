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

from agentjardinier.forecast import RAIN_STATES
from agentjardinier.ha_client import HaState
from agentjardinier.journal import validate_notation
from agentjardinier.sources import WEATHER_ENTITY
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
    # S4 trace (ADR 0010, migration 0008); null on rows written before it.
    origine: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    prompt: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    facteurs: Mapped[str | None] = mapped_column(sa.Text, nullable=True)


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
    # S3 flag deduced at push time (ADR 0010, migration 0008).
    actionnable: Mapped[bool | None] = mapped_column(sa.Boolean, nullable=True)


class Rating(Base):
    """One relevance note over a Sollicitation (M3, E7 - grilling Q8).

    Frozen since migration 0008: its rows were carried over to
    ``notations`` (ADR 0010) and it is never written again; nothing is
    erased.
    """

    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    sollicitation_id: Mapped[int] = mapped_column(sa.Integer, index=True)
    pertinent: Mapped[bool] = mapped_column(sa.Boolean)
    rated_at: Mapped[str] = mapped_column(sa.Text)


class Notation(Base):
    """One Notation over a pushed Sollicitation or an asked Conseil (ADR 0010).

    Append-only: re-rating inserts; reads keep the latest row per
    (``cible``, ``cible_id``). Values are checked by
    ``agentjardinier.journal``.
    """

    __tablename__ = "notations"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    cible: Mapped[str] = mapped_column(sa.Text)
    cible_id: Mapped[int] = mapped_column(sa.Integer)
    note: Mapped[str] = mapped_column(sa.Text)
    motif: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    canal: Mapped[str] = mapped_column(sa.Text)
    notee_le: Mapped[str] = mapped_column(sa.Text)


class CasMultifacteur(Base):
    """A multi-factor candidate confirmed by Arnaud (ADR 0010, S4): append-only."""

    __tablename__ = "cas_multifacteur"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    conseil_id: Mapped[int] = mapped_column(sa.Integer, index=True)
    raison: Mapped[str] = mapped_column(sa.Text)
    confirme_le: Mapped[str] = mapped_column(sa.Text)


class JobCall(Base):
    """One call of a Hermes job tool (ADR 0010): service-continuity proof."""

    __tablename__ = "appels_jobs"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    tool: Mapped[str] = mapped_column(sa.Text)
    appele_le: Mapped[str] = mapped_column(sa.Text, index=True)


class Incident(Base):
    """One failure of the Boucle or its channel (ADR 0011): append-only."""

    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(sa.Text)
    source: Mapped[str] = mapped_column(sa.Text)
    canal: Mapped[str] = mapped_column(sa.Text)
    detail: Mapped[str] = mapped_column(sa.Text)
    survenu_le: Mapped[str] = mapped_column(sa.Text, index=True)
    enregistre_le: Mapped[str] = mapped_column(sa.Text)


class LlmCall(Base):
    """One cascade call of the app (ADR 0011): cost material, append-only."""

    __tablename__ = "appels_llm"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    usage: Mapped[str] = mapped_column(sa.Text)
    maillon: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    echecs: Mapped[str] = mapped_column(sa.Text)  # JSON list
    tokens_entree: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    tokens_sortie: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    duree_ms: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    appele_le: Mapped[str] = mapped_column(sa.Text, index=True)


class AvisExpert(Base):
    """One exchange of an Avis de l'expert thread (issue #110): append-only text.

    No image column by design: the photo is never kept, only the text read on
    it (``observations``, JSON) and the link that read it.
    """

    __tablename__ = "avis_expert"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True, autoincrement=True)
    fil: Mapped[str] = mapped_column(sa.Text, index=True)
    plante: Mapped[str] = mapped_column(sa.Text, index=True)
    question: Mapped[str] = mapped_column(sa.Text)
    statut: Mapped[str] = mapped_column(sa.Text)  # "avis" | "oriente"
    texte: Mapped[str] = mapped_column(sa.Text)
    observations: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    certitude: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    photo_lue: Mapped[bool] = mapped_column(sa.Boolean)
    maillon_vision: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    maillon_texte: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    canal: Mapped[str] = mapped_column(sa.Text)
    cree_le: Mapped[str] = mapped_column(sa.Text, index=True)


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

    def last_rain_since(self, cutoff: datetime) -> str | None:
        """Latest weather snapshot at or after ``cutoff`` that reported rain."""
        with self._session_factory() as session:
            return session.scalar(
                sa.select(sa.func.max(Snapshot.horodatage)).where(
                    Snapshot.entity_id == WEATHER_ENTITY,
                    Snapshot.state.in_(sorted(RAIN_STATES)),
                    Snapshot.horodatage >= _utc_iso(cutoff),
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
        self,
        plante: str | None,
        maillon: str,
        texte: str,
        horodatage: str,
        *,
        origine: str | None = None,
        prompt: str | None = None,
        facteurs: dict[str, Any] | None = None,
    ) -> int:
        """Persist a generated Conseil; there is no deletion, ever.

        ``origine``/``prompt``/``facteurs`` are the S4 trace (ADR 0010).
        """
        with self._session_factory() as session, session.begin():
            row = AdviceLog(
                plante=plante,
                maillon=maillon,
                texte=texte,
                horodatage=horodatage,
                origine=origine,
                prompt=prompt,
                facteurs=(
                    json.dumps(facteurs, ensure_ascii=False)
                    if facteurs is not None
                    else None
                ),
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
        *,
        actionnable: bool,
    ) -> int:
        """Persist one pushed Sollicitation; there is no deletion, ever (#14).

        ``actionnable`` is the S3 flag deduced at push time (ADR 0010).
        """
        with self._session_factory() as session, session.begin():
            row = SollicitationLog(
                type=type_,
                plante=plante,
                cle=cle,
                texte=texte,
                envoyee_le=envoyee_le,
                actionnable=actionnable,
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
                    "origine": row.origine,
                    "facteurs": json.loads(row.facteurs) if row.facteurs else None,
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
                    "actionnable": row.actionnable,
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

    def create_notation(
        self,
        cible: str,
        cible_id: int,
        note: str,
        motif: str | None,
        canal: str,
        notee_le: str,
    ) -> int:
        """Append one Notation (ADR 0010); raises JournalError on bad values."""
        validate_notation(cible, note, motif, canal)
        with self._session_factory() as session, session.begin():
            row = Notation(
                cible=cible,
                cible_id=cible_id,
                note=note,
                motif=motif.strip() if motif and motif.strip() else None,
                canal=canal,
                notee_le=notee_le,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    def item_exists(self, cible: str, cible_id: int) -> bool:
        """Existence check of a rated item (404 on unknown ids)."""
        model = {"sollicitation": SollicitationLog, "conseil": AdviceLog, "avis": AvisExpert}[cible]
        with self._session_factory() as session:
            return (
                session.execute(
                    sa.select(model.id).where(model.id == cible_id)
                ).scalar_one_or_none()
                is not None
            )

    def latest_notations(
        self, cible: str, cible_ids: list[int], jusqu_au: str | None = None
    ) -> dict[int, dict[str, Any]]:
        """Latest Notation per item of one target family, newest row wins.

        ``jusqu_au`` (ISO, UTC): the Notation in force at that instant - the
        end of the catch-up (ADR 0011); later rows are ignored.
        """
        if not cible_ids:
            return {}
        query = sa.select(Notation).where(
            Notation.cible == cible, Notation.cible_id.in_(cible_ids)
        )
        if jusqu_au is not None:
            query = query.where(Notation.notee_le <= jusqu_au)
        with self._session_factory() as session:
            rows = session.execute(query.order_by(Notation.id)).scalars()
            latest: dict[int, Notation] = {}
            for row in rows:
                latest[row.cible_id] = row
            return {
                cid: {
                    "note": row.note,
                    "motif": row.motif,
                    "canal": row.canal,
                    "notee_le": row.notee_le,
                }
                for cid, row in latest.items()
            }

    def advice_by_id(self, advice_id: int) -> dict[str, Any] | None:
        """One Conseil with its S4 trace (factors parsed), or None."""
        with self._session_factory() as session:
            row = session.get(AdviceLog, advice_id)
            if row is None:
                return None
            return {
                "id": row.id,
                "plante": row.plante,
                "maillon": row.maillon,
                "texte": row.texte,
                "horodatage": row.horodatage,
                "origine": row.origine,
                "facteurs": json.loads(row.facteurs) if row.facteurs else None,
                "prompt": row.prompt,
            }

    def recent_asked_advice(self, limit: int = 50) -> list[dict[str, Any]]:
        """The most recent Conseils asked by Arnaud (origine demande, ADR 0010)."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AdviceLog)
                .where(AdviceLog.origine == "demande")
                .order_by(AdviceLog.id.desc())
                .limit(limit)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "plante": row.plante,
                    "texte": row.texte,
                    "horodatage": row.horodatage,
                }
                for row in rows
            ]

    def sollicitations_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Pushed Sollicitations on/after the cutoff ISO instant, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(SollicitationLog)
                .where(SollicitationLog.envoyee_le >= cutoff)
                .order_by(SollicitationLog.id)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "type": row.type,
                    "plante": row.plante,
                    "texte": row.texte,
                    "envoyee_le": row.envoyee_le,
                    "actionnable": row.actionnable,
                }
                for row in rows
            ]

    def asked_advice_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Conseils asked by Arnaud on/after the cutoff, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AdviceLog)
                .where(AdviceLog.origine == "demande", AdviceLog.horodatage >= cutoff)
                .order_by(AdviceLog.id)
            ).scalars()
            return [
                {"id": row.id, "plante": row.plante, "texte": row.texte, "horodatage": row.horodatage}
                for row in rows
            ]

    def advice_with_factors_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Every Conseil carrying factors on/after the cutoff (S4 candidates)."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AdviceLog)
                .where(AdviceLog.facteurs.is_not(None), AdviceLog.horodatage >= cutoff)
                .order_by(AdviceLog.id)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "plante": row.plante,
                    "origine": row.origine,
                    "horodatage": row.horodatage,
                    "facteurs": json.loads(row.facteurs),
                }
                for row in rows
            ]

    def create_cas(self, conseil_id: int, raison: str, confirme_le: str) -> int:
        """Append one confirmed multi-factor case (S4)."""
        with self._session_factory() as session, session.begin():
            row = CasMultifacteur(conseil_id=conseil_id, raison=raison, confirme_le=confirme_le)
            session.add(row)
            session.flush()
            return int(row.id)

    def latest_cas(
        self, conseil_ids: list[int], jusqu_au: str | None = None
    ) -> dict[int, dict[str, str]]:
        """Latest confirmation per Conseil id (as of ``jusqu_au`` when given)."""
        if not conseil_ids:
            return {}
        query = sa.select(CasMultifacteur).where(CasMultifacteur.conseil_id.in_(conseil_ids))
        if jusqu_au is not None:
            query = query.where(CasMultifacteur.confirme_le <= jusqu_au)
        with self._session_factory() as session:
            rows = session.execute(query.order_by(CasMultifacteur.id)).scalars()
            return {
                row.conseil_id: {"raison": row.raison, "confirme_le": row.confirme_le}
                for row in rows
            }

    def record_job_call(self, tool: str, appele_le: str) -> None:
        """Journal one Hermes job call: the service-continuity proof."""
        with self._session_factory() as session, session.begin():
            session.add(JobCall(tool=tool, appele_le=appele_le))

    def job_calls_since(self, cutoff: str) -> list[dict[str, str]]:
        """Job calls on/after the cutoff ISO instant, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(JobCall)
                .where(JobCall.appele_le >= cutoff)
                .order_by(JobCall.appele_le)
            ).scalars()
            return [{"tool": row.tool, "appele_le": row.appele_le} for row in rows]

    def create_incident(
        self,
        *,
        type_: str,
        source: str,
        canal: str,
        detail: str,
        survenu_le: str,
        enregistre_le: str,
    ) -> int:
        """Append one Incident (ADR 0011)."""
        with self._session_factory() as session, session.begin():
            row = Incident(
                type=type_,
                source=source,
                canal=canal,
                detail=detail,
                survenu_le=survenu_le,
                enregistre_le=enregistre_le,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    def incidents_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Incidents that happened on/after the cutoff ISO instant, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(Incident)
                .where(Incident.survenu_le >= cutoff)
                .order_by(Incident.survenu_le, Incident.id)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "type": row.type,
                    "source": row.source,
                    "canal": row.canal,
                    "detail": row.detail,
                    "survenu_le": row.survenu_le,
                    "enregistre_le": row.enregistre_le,
                }
                for row in rows
            ]

    def create_llm_call(
        self,
        *,
        usage: str,
        maillon: str | None,
        echecs: list[str],
        tokens_entree: int | None,
        tokens_sortie: int | None,
        duree_ms: int | None,
        appele_le: str,
    ) -> None:
        """Journal one cascade call (ADR 0011)."""
        with self._session_factory() as session, session.begin():
            session.add(
                LlmCall(
                    usage=usage,
                    maillon=maillon,
                    echecs=json.dumps(echecs, ensure_ascii=False),
                    tokens_entree=tokens_entree,
                    tokens_sortie=tokens_sortie,
                    duree_ms=duree_ms,
                    appele_le=appele_le,
                )
            )

    def llm_calls_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Cascade calls on/after the cutoff ISO instant, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(LlmCall)
                .where(LlmCall.appele_le >= cutoff)
                .order_by(LlmCall.appele_le, LlmCall.id)
            ).scalars()
            return [
                {
                    "usage": row.usage,
                    "maillon": row.maillon,
                    "echecs": json.loads(row.echecs),
                    "tokens_entree": row.tokens_entree,
                    "tokens_sortie": row.tokens_sortie,
                    "duree_ms": row.duree_ms,
                    "appele_le": row.appele_le,
                }
                for row in rows
            ]

    def create_avis(
        self,
        *,
        fil: str,
        plante: str,
        question: str,
        statut: str,
        texte: str,
        observations: list[dict[str, Any]] | None,
        certitude: str | None,
        photo_lue: bool,
        maillon_vision: str | None,
        maillon_texte: str | None,
        canal: str,
        cree_le: str,
    ) -> int:
        """Append one exchange of an Avis thread (issue #110)."""
        with self._session_factory() as session, session.begin():
            row = AvisExpert(
                fil=fil,
                plante=plante,
                question=question,
                statut=statut,
                texte=texte,
                observations=(
                    json.dumps(observations, ensure_ascii=False)
                    if observations is not None
                    else None
                ),
                certitude=certitude,
                photo_lue=photo_lue,
                maillon_vision=maillon_vision,
                maillon_texte=maillon_texte,
                canal=canal,
                cree_le=cree_le,
            )
            session.add(row)
            session.flush()
            return int(row.id)

    @staticmethod
    def _avis_dict(row: AvisExpert) -> dict[str, Any]:
        return {
            "id": row.id,
            "fil": row.fil,
            "plante": row.plante,
            "question": row.question,
            "statut": row.statut,
            "texte": row.texte,
            "observations": json.loads(row.observations) if row.observations else None,
            "certitude": row.certitude,
            "photo_lue": row.photo_lue,
            "maillon_vision": row.maillon_vision,
            "maillon_texte": row.maillon_texte,
            "canal": row.canal,
            "cree_le": row.cree_le,
        }

    def avis_du_fil(self, fil: str) -> list[dict[str, Any]]:
        """The exchanges of one thread, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AvisExpert).where(AvisExpert.fil == fil).order_by(AvisExpert.id)
            ).scalars()
            return [self._avis_dict(row) for row in rows]

    def recent_avis(self, limit: int = 50) -> list[dict[str, Any]]:
        """The latest Avis exchanges across threads, newest first (Journal)."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AvisExpert).order_by(AvisExpert.id.desc()).limit(limit)
            ).scalars()
            return [self._avis_dict(row) for row in rows]

    def avis_since(self, cutoff: str) -> list[dict[str, Any]]:
        """Avis exchanges created on/after the cutoff ISO instant, oldest first."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(AvisExpert)
                .where(AvisExpert.cree_le >= cutoff)
                .order_by(AvisExpert.id)
            ).scalars()
            return [self._avis_dict(row) for row in rows]

    def count_avis_since(self, cutoff: str, statut: str | None = None) -> int:
        """Exchanges created on/after the cutoff ISO instant, optionally by statut."""
        with self._session_factory() as session:
            query = sa.select(sa.func.count(AvisExpert.id)).where(AvisExpert.cree_le >= cutoff)
            if statut is not None:
                query = query.where(AvisExpert.statut == statut)
            return int(session.execute(query).scalar_one())

    def recent_incidents(self, limit: int = 30) -> list[dict[str, Any]]:
        """The latest Incidents by occurrence, newest first (Journal)."""
        with self._session_factory() as session:
            rows = session.execute(
                sa.select(Incident)
                .order_by(Incident.survenu_le.desc(), Incident.id.desc())
                .limit(limit)
            ).scalars()
            return [
                {
                    "id": row.id,
                    "type": row.type,
                    "source": row.source,
                    "canal": row.canal,
                    "detail": row.detail,
                    "survenu_le": row.survenu_le,
                    "enregistre_le": row.enregistre_le,
                }
                for row in rows
            ]
