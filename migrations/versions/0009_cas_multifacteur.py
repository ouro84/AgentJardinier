"""Confirmed multi-factor cases (ADR 0010, S4, issue #22).

Append-only: Arnaud confirms a candidate Conseil with the reason no Home
Assistant rule would have produced it. Nothing is ever erased.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cas_multifacteur",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("conseil_id", sa.Integer(), nullable=False, index=True),
        sa.Column("raison", sa.Text(), nullable=False),
        sa.Column("confirme_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("cas_multifacteur")
