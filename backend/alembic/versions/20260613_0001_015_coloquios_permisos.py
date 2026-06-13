"""015 — Agregar permisos coloquios:gestionar y coloquios:reservar al catálogo RBAC.

Revision ID: f9a8b7c6d5e4
Revises: d0e1f2a3b4c5
Create Date: 2026-06-13
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f9a8b7c6d5e4"
down_revision: Union[str, None] = "d0e1f2a3b4c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Insertar permisos faltantes (idempotente via ON CONFLICT)
    conn.execute(sa.text("""
        INSERT INTO permisos (id, nombre, descripcion)
        VALUES
            (gen_random_uuid(), 'coloquios:gestionar', 'Gestionar convocatorias y resultados de coloquios'),
            (gen_random_uuid(), 'coloquios:reservar',  'Reservar turno de coloquio (ALUMNO)')
        ON CONFLICT (nombre) DO NOTHING
    """))

    # 2. Asignar coloquios:gestionar a COORDINADOR y ADMIN (por tenant)
    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permisos p
        WHERE r.nombre IN ('COORDINADOR', 'ADMIN')
          AND p.nombre = 'coloquios:gestionar'
          AND r.deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM rol_permiso rp
              WHERE rp.rol_id = r.id AND rp.permiso_id = p.id
          )
    """))

    # 3. Asignar coloquios:reservar a ALUMNO (por tenant)
    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permisos p
        WHERE r.nombre = 'ALUMNO'
          AND p.nombre = 'coloquios:reservar'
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
            SELECT id FROM permisos
            WHERE nombre IN ('coloquios:gestionar', 'coloquios:reservar')
        )
    """))

    conn.execute(sa.text("""
        DELETE FROM permisos
        WHERE nombre IN ('coloquios:gestionar', 'coloquios:reservar')
    """))
