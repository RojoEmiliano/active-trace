"""004_audit_log — Tabla audit_log, triggers de inmutabilidad y seed de impersonacion:usar (C-05).

Creates:
  - audit_log: append-only audit ledger with all fields
  - Composite index ix_audit_log_tenant_fecha (tenant_id, fecha_hora)
  - PostgreSQL function fn_audit_log_immutable() — raises EXCEPTION on UPDATE/DELETE
  - Triggers tg_audit_log_no_update / tg_audit_log_no_delete
  - Seed: permiso 'impersonacion:usar' (ON CONFLICT DO NOTHING — already in 003)
  - Seed: assign impersonacion:usar to ADMIN role on all existing tenants

Note: 'impersonacion:usar' was already seeded in migration 003 as part of the RBAC
      permission catalog. This migration uses ON CONFLICT DO NOTHING for idempotency
      and focuses on the trigger + table creation. If 003 hasn't run, the INSERT
      ensures the permiso exists either way.

Revision ID: 4b7e9a2f1c38
Revises: c3f84a9d1e02 (003_rbac)
Create Date: 2026-06-07 00:01:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

# revision identifiers, used by Alembic.
revision: str = '4b7e9a2f1c38'
down_revision: Union[str, None] = 'c3f84a9d1e02'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---------------------------------------------------------------------- #
    # 1. Crear tabla audit_log
    # ---------------------------------------------------------------------- #
    op.create_table(
        "audit_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id"),
            nullable=False,
        ),
        sa.Column(
            "impersonado_id",
            UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id"),
            nullable=True,
        ),
        sa.Column("materia_id", UUID(as_uuid=True), nullable=True),
        sa.Column("accion", sa.String(100), nullable=False),
        sa.Column("detalle", JSONB, nullable=True),
        sa.Column("filas_afectadas", sa.Integer, nullable=False, server_default="0"),
        sa.Column("ip", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        sa.Column(
            "fecha_hora",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # Composite index for per-tenant temporal queries
    op.create_index(
        "ix_audit_log_tenant_fecha",
        "audit_log",
        ["tenant_id", "fecha_hora"],
    )

    # ---------------------------------------------------------------------- #
    # 2. Crear función y triggers de inmutabilidad
    # ---------------------------------------------------------------------- #
    op.execute("""
        CREATE OR REPLACE FUNCTION fn_audit_log_immutable()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log is immutable — no updates or deletes allowed';
        END $$;
    """)

    op.execute("""
        CREATE TRIGGER tg_audit_log_no_update
            BEFORE UPDATE ON audit_log
            FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable();
    """)

    op.execute("""
        CREATE TRIGGER tg_audit_log_no_delete
            BEFORE DELETE ON audit_log
            FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable();
    """)

    # ---------------------------------------------------------------------- #
    # 3. Seed — permiso 'impersonacion:usar' (idempotente — ya en migración 003)
    # ---------------------------------------------------------------------- #
    conn = op.get_bind()

    permiso_id = uuid.uuid4()
    conn.execute(
        sa.text(
            "INSERT INTO permisos (id, nombre, descripcion) "
            "VALUES (:id, :nombre, :desc) "
            "ON CONFLICT (nombre) DO NOTHING"
        ),
        {
            "id": permiso_id,
            "nombre": "impersonacion:usar",
            "desc": "Impersonar usuarios (soporte/admin)",
        },
    )

    # Recover the actual id (may differ if already existed from migration 003)
    row = conn.execute(
        sa.text("SELECT id FROM permisos WHERE nombre = 'impersonacion:usar'")
    ).fetchone()
    if row is None:
        # Should not happen after INSERT above, but guard against it
        return
    actual_permiso_id = row[0]

    # ---------------------------------------------------------------------- #
    # 4. Seed — asignar impersonacion:usar al rol ADMIN de todos los tenants
    # ---------------------------------------------------------------------- #
    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()

    for (tenant_id,) in tenants:
        # Get the ADMIN role for this tenant
        admin_row = conn.execute(
            sa.text(
                "SELECT id FROM roles "
                "WHERE tenant_id = :tid AND nombre = 'ADMIN' AND deleted_at IS NULL"
            ),
            {"tid": tenant_id},
        ).fetchone()

        if admin_row is None:
            continue  # No ADMIN role for this tenant (shouldn't happen after 003)

        admin_rol_id = admin_row[0]

        conn.execute(
            sa.text(
                "INSERT INTO rol_permiso (rol_id, permiso_id) "
                "VALUES (:rid, :pid) "
                "ON CONFLICT DO NOTHING"
            ),
            {"rid": admin_rol_id, "pid": actual_permiso_id},
        )


def downgrade() -> None:
    # Remove triggers and function first (table must exist for DROP TRIGGER)
    op.execute("DROP TRIGGER IF EXISTS tg_audit_log_no_delete ON audit_log;")
    op.execute("DROP TRIGGER IF EXISTS tg_audit_log_no_update ON audit_log;")
    op.execute("DROP FUNCTION IF EXISTS fn_audit_log_immutable();")

    # Drop the audit_log table (and its indexes)
    op.drop_index("ix_audit_log_tenant_fecha", table_name="audit_log")
    op.drop_table("audit_log")

    # Remove the impersonacion:usar permission and its role assignments
    # (Only remove it if it was NOT seeded by migration 003 — but since 003
    # already includes it, we DON'T delete it here to avoid breaking 003's state.
    # The downgrade only removes the table/triggers; permissions stay.)
