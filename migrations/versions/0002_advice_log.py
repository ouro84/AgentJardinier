"""Advice log: every generated Conseil is stored (issue #11, verdict).

M5 reads this table for the relevance journal; F14 (M3) reads it for the
plant sheet history. No deletion route exists or ever will.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "advice_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        # Nullable: a Conseil over the whole inventory has no single plant.
        sa.Column("plante", sa.Text(), nullable=True),
        sa.Column("maillon", sa.Text(), nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("horodatage", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("advice_log")
