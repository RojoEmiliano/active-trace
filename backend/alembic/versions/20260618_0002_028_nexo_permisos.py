"""028 — Permisos operativos para el rol NEXO.

El NEXO es un rol de articulación/enlace transversal entre la institución
y grupos de docentes o alumnos. Necesita:

  atrasados:ver    → accede al Monitor institucional (vista global de alumnos
                     en riesgo académico, sin estar atado a una materia)
  avisos:publicar  → puede publicar avisos institucionales para docentes/alumnos
                     (función central del rol: difundir información)

No recibe:
  comunicacion:enviar  → en la UI solo aplica dentro de comisiones propias
  equipos:asignar      → eso es COORDINADOR
  estructura:gestionar → eso es ADMIN

IDEMPOTENTE: usa ON CONFLICT DO NOTHING.

Revision ID: a8b9c0d1e2f3
Revises:     f7a8b9c0d1e2
Create Date: 2026-06-18
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a8b9c0d1e2f3"
down_revision: Union[str, None] = "f7a8b9c0d1e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEXO_PERMISOS_NUEVOS = ["atrasados:ver", "avisos:publicar"]


def upgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    rol_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE nombre = 'NEXO' AND tenant_id = :t AND deleted_at IS NULL"),
        {"t": tenant_id},
    ).fetchone()
    if rol_row is None:
        return

    rol_id = str(rol_row[0])

    for permiso_nombre in NEXO_PERMISOS_NUEVOS:
        permiso_row = conn.execute(
            sa.text("SELECT id FROM permisos WHERE nombre = :n"),
            {"n": permiso_nombre},
        ).fetchone()
        if permiso_row is None:
            continue
        permiso_id = str(permiso_row[0])

        conn.execute(sa.text("""
            INSERT INTO rol_permiso (rol_id, permiso_id)
            VALUES (:rol_id, :permiso_id)
            ON CONFLICT DO NOTHING
        """), {"rol_id": rol_id, "permiso_id": permiso_id})


def downgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    rol_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE nombre = 'NEXO' AND tenant_id = :t AND deleted_at IS NULL"),
        {"t": tenant_id},
    ).fetchone()
    if rol_row is None:
        return

    rol_id = str(rol_row[0])

    for permiso_nombre in NEXO_PERMISOS_NUEVOS:
        permiso_row = conn.execute(
            sa.text("SELECT id FROM permisos WHERE nombre = :n"),
            {"n": permiso_nombre},
        ).fetchone()
        if permiso_row is None:
            continue
        permiso_id = str(permiso_row[0])

        conn.execute(sa.text("""
            UPDATE rol_permiso SET deleted_at = now()
            WHERE rol_id = :rol_id AND permiso_id = :permiso_id AND deleted_at IS NULL
        """), {"rol_id": rol_id, "permiso_id": permiso_id})
