"""018 — Agregar permisos faltantes al catálogo RBAC.

Los siguientes permisos se usan en require_permission() del backend pero nunca
fueron insertados en la tabla permisos ni asignados a ningún rol:

  - calificaciones:ver   → umbral.py + calificaciones.py (GET endpoints)
  - padron:cargar        → padron.py (POST/DELETE endpoints)
  - padron:ver           → padron.py (GET endpoints)
  - encuentros:ver       → encuentros/router.py (GET endpoint)

Sin esta migración todos esos endpoints devuelven 403 para cualquier usuario.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-06-13
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Permisos a insertar: (nombre, descripcion)
NUEVOS_PERMISOS = [
    ("calificaciones:ver",   "Ver calificaciones e importaciones anteriores"),
    ("padron:cargar",        "Cargar/actualizar el padrón de alumnos"),
    ("padron:ver",           "Ver el padrón de alumnos del tenant"),
    ("encuentros:ver",       "Ver encuentros propios (docente) o todos (coordinador/admin)"),
]

# Asignaciones: permiso -> lista de roles que lo reciben
ASIGNACIONES: dict[str, list[str]] = {
    "calificaciones:ver": ["TUTOR", "PROFESOR", "COORDINADOR", "ADMIN"],
    "padron:cargar":      ["COORDINADOR", "ADMIN"],
    "padron:ver":         ["TUTOR", "PROFESOR", "COORDINADOR", "ADMIN"],
    "encuentros:ver":     ["TUTOR", "PROFESOR", "COORDINADOR", "ADMIN"],
}


def upgrade() -> None:
    conn = op.get_bind()

    for nombre, descripcion in NUEVOS_PERMISOS:
        conn.execute(sa.text("""
            INSERT INTO permisos (id, nombre, descripcion)
            VALUES (gen_random_uuid(), :nombre, :desc)
            ON CONFLICT (nombre) DO NOTHING
        """), {"nombre": nombre, "desc": descripcion})

    for nombre, roles in ASIGNACIONES.items():
        for rol in roles:
            conn.execute(sa.text("""
                INSERT INTO rol_permiso (rol_id, permiso_id)
                SELECT r.id, p.id
                FROM roles r
                CROSS JOIN permisos p
                WHERE r.nombre = :rol
                  AND p.nombre = :permiso
                  AND r.deleted_at IS NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM rol_permiso rp
                      WHERE rp.rol_id = r.id AND rp.permiso_id = p.id
                  )
            """), {"rol": rol, "permiso": nombre})


def downgrade() -> None:
    conn = op.get_bind()

    nombres = [p[0] for p in NUEVOS_PERMISOS]
    for nombre in nombres:
        conn.execute(sa.text("""
            DELETE FROM rol_permiso
            WHERE permiso_id = (SELECT id FROM permisos WHERE nombre = :nombre)
        """), {"nombre": nombre})
        conn.execute(sa.text("""
            DELETE FROM permisos WHERE nombre = :nombre
        """), {"nombre": nombre})
