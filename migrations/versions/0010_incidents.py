"""Incidents journal (ADR 0011, issue #23).

Append-only: one row per failure of the Boucle or its channel, written by
the app (``source`` app) or declared by Arnaud (``source`` arnaud, through
the UI or Hermes). ``survenu_le`` is when it happened, ``enregistre_le``
when it was recorded. Nothing is ever erased.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("canal", sa.Text(), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("survenu_le", sa.Text(), nullable=False, index=True),
        sa.Column("enregistre_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("incidents")
