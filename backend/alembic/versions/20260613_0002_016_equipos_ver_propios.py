"""016 — Merge branches + agregar permiso equipos:ver-propios al catálogo RBAC.

Merge point: une la rama de liquidaciones (e5f7a9b3c124) con la rama
de coloquios/fixes (f9a8b7c6d5e4) en un único head lineal.

Además agrega el permiso `equipos:ver-propios` para la página Mis Equipos (C-27).

Revision ID: 7a8b9c0d1e2f
Revises: e5f7a9b3c124, f9a8b7c6d5e4
Create Date: 2026-06-13
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7a8b9c0d1e2f"
down_revision: Union[str, Sequence[str], None] = ("e5f7a9b3c124", "f9a8b7c6d5e4")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Insertar permiso (idempotente)
    conn.execute(sa.text("""
        INSERT INTO permisos (id, nombre, descripcion)
        VALUES (gen_random_uuid(), 'equipos:ver-propios', 'Ver las propias asignaciones docentes')
        ON CONFLICT (nombre) DO NOTHING
    """))

    # 2. Asignar a TUTOR, PROFESOR, NEXO, COORDINADOR, ADMIN (por tenant)
    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permisos p
        WHERE r.nombre IN ('TUTOR', 'PROFESOR', 'NEXO', 'COORDINADOR', 'ADMIN')
          AND p.nombre = 'equipos:ver-propios'
          AND r.deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM rol_permiso rp
              WHERE rp.rol_id = r.id AND rp.permiso_id = p.id
          )
    """))


def downgrade() -> None:
    conn = op.get_bind()

    conn.execute(sa.text("""
        DELETE FROM rol_permiso
        WHERE permiso_id IN (
            SELECT id FROM permisos WHERE nombre = 'equipos:ver-propios'
        )
    """))

    conn.execute(sa.text("""
        DELETE FROM permisos WHERE nombre = 'equipos:ver-propios'
    """))
