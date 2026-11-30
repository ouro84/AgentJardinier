"""Refusals of Fiche espèce revisions (ADR 0009, issue #65).

Append-only, like the revisions themselves: a refusal points at the revision
it refuses, which then stops being the truth (the previous revision comes
back, or the species is an Ébauche again). Nothing is ever erased.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "refus_fiches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("revision_id", sa.Integer(), nullable=False, index=True),
        sa.Column("espece", sa.Text(), nullable=False, index=True),
        sa.Column("motif", sa.Text(), nullable=False),
        sa.Column("auteur", sa.Text(), nullable=False),
        sa.Column("refuse_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("refus_fiches")
