"""Relevés lumière: one row per polling cycle from the image Source (M4, #20).

Append-only and never purged (grilling M4, 2026-11-29): the readings are
the knowledge base on the salon light, unlike the raw snapshots. No image is
stored - only the category and the two ROI measures (nullable when no frame
could be read).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "releves_lumiere",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("horodatage", sa.Text(), nullable=False, index=True),
        sa.Column("lumiere", sa.Text(), nullable=False),
        sa.Column("soleil", sa.Text(), nullable=True),
        sa.Column("luminance", sa.Float(), nullable=True),
        sa.Column("saturation", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("releves_lumiere")
