"""031 — Quitar auditoria:ver del rol COORDINADOR.

El scope D-03 filtra el audit_log por materia_id del COORDINADOR.
Los eventos globales (AUTH_LOGIN, etc.) no llevan materia_id, por lo que
el panel siempre muestra vacío para este rol — el permiso no agrega valor.

auditoria:ver queda exclusivamente en: ADMIN, FINANZAS, NEXO.

Revision ID: d1e2f3a4b5c6
Revises:     c0d1e2f3a4b5
Create Date: 2026-06-18
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d1e2f3a4b5c6"
down_revision: Union[str, None] = "c0d1e2f3a4b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    rol_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE nombre = 'COORDINADOR' AND tenant_id = :t AND deleted_at IS NULL"),
        {"t": tenant_id},
    ).fetchone()
    if rol_row is None:
        return

    permiso_row = conn.execute(
        sa.text("SELECT id FROM permisos WHERE nombre = 'auditoria:ver'"),
    ).fetchone()
    if permiso_row is None:
        return

    conn.execute(sa.text("""
        UPDATE rol_permiso
        SET deleted_at = now()
        WHERE rol_id = :rol_id AND permiso_id = :permiso_id AND deleted_at IS NULL
    """), {"rol_id": str(rol_row[0]), "permiso_id": str(permiso_row[0])})


def downgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    rol_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE nombre = 'COORDINADOR' AND tenant_id = :t AND deleted_at IS NULL"),
        {"t": tenant_id},
    ).fetchone()
    if rol_row is None:
        return

    permiso_row = conn.execute(
        sa.text("SELECT id FROM permisos WHERE nombre = 'auditoria:ver'"),
    ).fetchone()
    if permiso_row is None:
        return

    conn.execute(sa.text("""
        INSERT INTO rol_permiso (rol_id, permiso_id)
        VALUES (:rol_id, :permiso_id)
        ON CONFLICT DO NOTHING
    """), {"rol_id": str(rol_row[0]), "permiso_id": str(permiso_row[0])})
