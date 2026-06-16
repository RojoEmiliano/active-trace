"""020 — add materia.categoria column (RN-33).

Adds a free-text VARCHAR(50) nullable column to the materia table for
plus salarial calculation by category (RN-33).

C-37: materia-categoria-y-rn33
  - RN-33: plus salarial varies by materia category
  - Free-text VARCHAR(50) instead of ENUM to avoid migrations per tenant category
  - NULL = no category assigned (falls back to "sin_categoria" in service logic)

Revision ID: f6e5d4c3b2a1
Revises: e0f1a2b3c4d5
Create Date: 2026-06-16 10:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6e5d4c3b2a1"
down_revision: Union[str, None] = "e0f1a2b3c4d5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "materia",
        sa.Column(
            "categoria",
            sa.String(50),
            nullable=True,
            comment="Categoría de la materia para cálculo de plus salarial (RN-33)",
        ),
    )


def downgrade() -> None:
    op.drop_column("materia", "categoria")
