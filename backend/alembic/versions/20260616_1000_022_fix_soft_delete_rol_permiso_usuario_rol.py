"""022 — fix: soft delete on rol_permiso and usuario_rol (fix-tenant-isolation-gaps).

Adds deleted_at (TIMESTAMPTZ, nullable) to rol_permiso and usuario_roles tables
so that revocar_permiso() and desasignar_rol() can perform soft deletes instead
of hard deletes, restoring the audit append-only invariant.

No backfill required: existing rows are active (deleted_at = NULL).

Revision ID: a1b2c3d4e5f6
Revises: f6e5d4c3b2a1
Create Date: 2026-06-16 10:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f6e5d4c3b2a1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "rol_permiso",
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft delete timestamp — NULL = activo",
        ),
    )
    op.add_column(
        "usuario_roles",
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft delete timestamp — NULL = activo",
        ),
    )


def downgrade() -> None:
    op.drop_column("usuario_roles", "deleted_at")
    op.drop_column("rol_permiso", "deleted_at")
