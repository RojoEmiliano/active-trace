"""017 — Agregar permiso guardias:ver al catálogo RBAC.

guardias:ver no estaba en el catálogo ni asignado a ningún rol,
lo que causaba 403 en /api/v1/guardias/export para todos.

También asigna guardias:registrar a COORDINADOR y ADMIN para que puedan
ver la página de guardias y registrar si es necesario.

Revision ID: b2c3d4e5f6a7
Revises: 7a8b9c0d1e2f
Create Date: 2026-06-13
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "7a8b9c0d1e2f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Insertar guardias:ver (idempotente)
    conn.execute(sa.text("""
        INSERT INTO permisos (id, nombre, descripcion)
        VALUES (gen_random_uuid(), 'guardias:ver', 'Ver todas las guardias del tenant (COORDINADOR/ADMIN)')
        ON CONFLICT (nombre) DO NOTHING
    """))

    # 2. Asignar guardias:ver a COORDINADOR y ADMIN
    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permisos p
        WHERE r.nombre IN ('COORDINADOR', 'ADMIN')
          AND p.nombre = 'guardias:ver'
          AND r.deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM rol_permiso rp
              WHERE rp.rol_id = r.id AND rp.permiso_id = p.id
          )
    """))

    # 3. Asignar guardias:registrar a COORDINADOR y ADMIN (acceso al menú + registro)
    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permisos p
        WHERE r.nombre IN ('COORDINADOR', 'ADMIN')
          AND p.nombre = 'guardias:registrar'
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
            SELECT id FROM permisos WHERE nombre = 'guardias:ver'
        )
    """))

    conn.execute(sa.text("""
        DELETE FROM permisos WHERE nombre = 'guardias:ver'
    """))
