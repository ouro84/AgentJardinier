"""Ratings: the relevance journal notes (M3, E7 - grilling Q8).

Append-only, like every journal in this service: re-rating a
Sollicitation inserts a new row, reads keep the latest per
``sollicitation_id``. UI-only channel in M3; a future Hermes channel
(M5) would write the same table, no migration.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ratings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sollicitation_id", sa.Integer(), nullable=False, index=True),
        sa.Column("pertinent", sa.Boolean(), nullable=False),
        sa.Column("rated_at", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("ratings")
