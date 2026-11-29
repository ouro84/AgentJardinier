"""Agent's sourced memory: one row per Fiche espèce revision (ADR 0008, #21).

Append-only: a revision is never updated nor deleted; the last appended
revision per species is the truth. The fiche itself is a validated JSON
document (contract in ``agentjardinier.species``): the schema can grow
without a migration. Seeded once with the 25 sourced fiches of
``migrations/seeds/especes_v1.yaml`` (author « amorce »).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-29
"""

import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

import sqlalchemy as sa
from alembic import op

from agentjardinier.species import charger_amorce

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEED = Path(__file__).resolve().parents[1] / "seeds" / "especes_v1.yaml"


def upgrade() -> None:
    table = op.create_table(
        "connaissances_especes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("espece", sa.Text(), nullable=False, index=True),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.Column("auteur", sa.Text(), nullable=False),
        sa.Column("revise_le", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    rows = []
    for fiche in charger_amorce(SEED):
        contenu = asdict(fiche)
        auteur = contenu.pop("auteur")
        revise_le = contenu.pop("revise_le")
        rows.append(
            {
                "espece": fiche.espece,
                "contenu": json.dumps(contenu, ensure_ascii=False),
                "auteur": auteur,
                "revise_le": revise_le,
            }
        )
    op.bulk_insert(table, rows)


def downgrade() -> None:
    op.drop_table("connaissances_especes")
