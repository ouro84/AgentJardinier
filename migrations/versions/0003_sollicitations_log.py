"""Sollicitations log: every pushed Sollicitation is journaled (issue #14).

Append-only, like declarations and advice_log. The silence window of a
dedup key (``cle``) is its latest ``envoyee_le``; M5 reads the whole table
as its relevance-journal material (PRD F19).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sollicitations_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        # Nullable: global consignes (weather) have no single plant.
        sa.Column("plante", sa.Text(), nullable=True),
        sa.Column("cle", sa.Text(), nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("envoyee_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("sollicitations_log")
