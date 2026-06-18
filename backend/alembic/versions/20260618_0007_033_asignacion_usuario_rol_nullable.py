"""033 — asignacion: usuario_id y rol_id nullable (materia sin docente).

Permite registrar una materia en una carrera/cohorte sin asignar docente todavía.

Revision ID: f3g4h5i6j7k8
Revises: e2f3a4b5c6d7
Create Date: 2026-06-18
"""
from __future__ import annotations

from typing import Union

from alembic import op

revision: str = "f3g4h5i6j7k8"
down_revision: Union[str, None] = "e2f3a4b5c6d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("asignaciones", "usuario_id", nullable=True)
    op.alter_column("asignaciones", "rol_id", nullable=True)


def downgrade() -> None:
    # Solo reversible si no hay filas con NULL en esas columnas
    op.alter_column("asignaciones", "usuario_id", nullable=False)
    op.alter_column("asignaciones", "rol_id", nullable=False)
