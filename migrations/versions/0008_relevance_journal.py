"""Relevance journal (ADR 0010, issue #22): Notations, actionnable, job calls.

- ``notations``: one Notation over a pushed Sollicitation or an asked
  Conseil (pertinent / non_pertinent / dangereux, motif, channel ui/hermes).
  Append-only; the M3 ``ratings`` rows are carried over and ``ratings`` is
  frozen (never written again, nothing erased).
- ``advice_log`` gains ``origine`` (demande/recap), ``prompt`` and
  ``facteurs`` (JSON): the S4 trace. Null on rows written before 0008.
- ``sollicitations_log`` gains ``actionnable`` (S3), backfilled with the
  ADR 0010 rule frozen here: the four action families are actionable, the
  recap only when it carried its Conseil.
- ``appels_jobs``: one row per call of a Hermes job tool, the proof of
  service continuity.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cible", sa.Text(), nullable=False),
        sa.Column("cible_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("motif", sa.Text(), nullable=True),
        sa.Column("canal", sa.Text(), nullable=False),
        sa.Column("notee_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notations_cible", "notations", ["cible", "cible_id"])
    op.execute(
        "INSERT INTO notations (cible, cible_id, note, motif, canal, notee_le)"
        " SELECT 'sollicitation', sollicitation_id,"
        " CASE WHEN pertinent THEN 'pertinent' ELSE 'non_pertinent' END,"
        " NULL, 'ui', rated_at FROM ratings ORDER BY id"
    )

    op.add_column("advice_log", sa.Column("origine", sa.Text(), nullable=True))
    op.add_column("advice_log", sa.Column("prompt", sa.Text(), nullable=True))
    op.add_column("advice_log", sa.Column("facteurs", sa.Text(), nullable=True))

    op.add_column(
        "sollicitations_log", sa.Column("actionnable", sa.Boolean(), nullable=True)
    )
    op.execute(
        "UPDATE sollicitations_log SET actionnable = CASE"
        " WHEN type IN ('alerte_etat', 'retard', 'consigne_meteo', 'guidance') THEN 1"
        " WHEN type = 'recap'"
        "  AND instr(texte, 'Conseil de la semaine :' || char(10)) > 0 THEN 1"
        " ELSE 0 END"
    )

    op.create_table(
        "appels_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tool", sa.Text(), nullable=False),
        sa.Column("appele_le", sa.Text(), nullable=False, index=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("appels_jobs")
    with op.batch_alter_table("sollicitations_log") as batch:
        batch.drop_column("actionnable")
    with op.batch_alter_table("advice_log") as batch:
        batch.drop_column("facteurs")
        batch.drop_column("prompt")
        batch.drop_column("origine")
    op.drop_index("ix_notations_cible", table_name="notations")
    op.drop_table("notations")
