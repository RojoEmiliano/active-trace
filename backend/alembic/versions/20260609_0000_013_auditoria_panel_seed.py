"""013_auditoria_panel_seed — Seed idempotente del permiso auditoria:ver (C-19).

El permiso 'auditoria:ver' y su asignación a los roles ADMIN, COORDINADOR,
FINANZAS y NEXO ya existen desde la migración 003_rbac. Esta migración es
un seed defensivo idempotente — garantiza que el permiso exista aunque la
migración 003 haya corrido sin él (instalaciones antiguas).

No crea tablas ni columnas nuevas — solo datos (ON CONFLICT DO NOTHING).

Revision ID: c19a0001b002
Revises: b3c4d5e6f7a8 (012_tarea_comentario_tarea)
Create Date: 2026-06-09 00:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "c19a0001b002"
down_revision: Union[str, None] = "b3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Roles que deben tener auditoria:ver
_ROLES_CON_AUDITORIA = ("ADMIN", "COORDINADOR", "FINANZAS", "NEXO")


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Insertar permiso si no existe (idempotente)
    permiso_id = uuid.uuid4()
    conn.execute(
        sa.text(
            "INSERT INTO permisos (id, nombre, descripcion) "
            "VALUES (:id, :nombre, :desc) "
            "ON CONFLICT (nombre) DO NOTHING"
        ),
        {
            "id": permiso_id,
            "nombre": "auditoria:ver",
            "desc": "Ver panel de auditoría y métricas",
        },
    )

    # Recuperar el id real (puede diferir si ya existía desde migración 003)
    row = conn.execute(
        sa.text("SELECT id FROM permisos WHERE nombre = 'auditoria:ver'")
    ).fetchone()
    if row is None:
        return  # No debería pasar tras el INSERT anterior
    actual_permiso_id = row[0]

    # 2. Asignar a los roles de todos los tenants (idempotente)
    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()

    for (tenant_id,) in tenants:
        for rol_nombre in _ROLES_CON_AUDITORIA:
            rol_row = conn.execute(
                sa.text(
                    "SELECT id FROM roles "
                    "WHERE tenant_id = :tid AND nombre = :nombre AND deleted_at IS NULL"
                ),
                {"tid": tenant_id, "nombre": rol_nombre},
            ).fetchone()

            if rol_row is None:
                continue

            conn.execute(
                sa.text(
                    "INSERT INTO rol_permiso (rol_id, permiso_id) "
                    "VALUES (:rid, :pid) "
                    "ON CONFLICT DO NOTHING"
                ),
                {"rid": rol_row[0], "pid": actual_permiso_id},
            )


def downgrade() -> None:
    # No se elimina el permiso — es parte del catálogo base del sistema.
    # Downgrade es no-op intencionalmente.
    pass
