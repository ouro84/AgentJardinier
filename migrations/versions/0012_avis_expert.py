"""Avis de l'expert: one row per exchange of a thread (issue #110).

Append-only text. Never the photo: the table has no image column, only the
text of the question, the Avis, the observations read on the photo (text) and
the links that served them.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "avis_expert",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("fil", sa.Text(), nullable=False, index=True),
        sa.Column("plante", sa.Text(), nullable=False, index=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("statut", sa.Text(), nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("observations", sa.Text(), nullable=True),
        sa.Column("certitude", sa.Text(), nullable=True),
        sa.Column("photo_lue", sa.Boolean(), nullable=False),
        sa.Column("maillon_vision", sa.Text(), nullable=True),
        sa.Column("maillon_texte", sa.Text(), nullable=True),
        sa.Column("canal", sa.Text(), nullable=False),
        sa.Column("cree_le", sa.Text(), nullable=False, index=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("avis_expert")
