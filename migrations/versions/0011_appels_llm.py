"""Journal of the app's LLM calls (ADR 0011, issue #23).

Append-only, one row per cascade call (Conseil asked, Conseil of the recap,
photo vision): winning link (null when exhausted), fallen links as a JSON
list, tokens when reported, duration. Never the text nor a key.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "appels_llm",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("usage", sa.Text(), nullable=False),
        sa.Column("maillon", sa.Text(), nullable=True),
        sa.Column("echecs", sa.Text(), nullable=False),
        sa.Column("tokens_entree", sa.Integer(), nullable=True),
        sa.Column("tokens_sortie", sa.Integer(), nullable=True),
        sa.Column("duree_ms", sa.Integer(), nullable=True),
        sa.Column("appele_le", sa.Text(), nullable=False, index=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("appels_llm")
