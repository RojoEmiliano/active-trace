"""030 — Limpieza de asignaciones base duplicadas del seed.

El seed de desarrollo creó asignaciones de rol sin materia (asignaciones base)
duplicadas para varios usuarios (Admin, COORDINADOR, FINANZAS, PROFESOR, TUTOR,
NEXO, ALUMNO). Se conserva la más antigua por (usuario_id, rol_id, materia_id)
y se hace soft-delete de las restantes.

Revision ID: c0d1e2f3a4b5
Revises:     b9c0d1e2f3a4
Create Date: 2026-06-18
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c0d1e2f3a4b5"
down_revision: Union[str, None] = "b9c0d1e2f3a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE asignaciones
        SET deleted_at = now()
        WHERE deleted_at IS NULL
          AND id NOT IN (
              SELECT DISTINCT ON (usuario_id, rol_id, materia_id, cohorte_id)
                     id
              FROM asignaciones
              WHERE deleted_at IS NULL
              ORDER BY usuario_id, rol_id, materia_id, cohorte_id, created_at ASC
          )
    """))


def downgrade() -> None:
    pass
