"""005_estructura_academica — Tablas carrera, cohorte, materia y permiso estructura:gestionar (C-06).

Creates:
  - carrera: programa académico del tenant
  - cohorte: camada de estudiantes de una carrera
  - materia: catálogo de asignaturas del tenant

Seed (idempotente con ON CONFLICT DO NOTHING):
  - Permiso 'estructura:gestionar' en la tabla permisos
  - Asignación del permiso al rol ADMIN en todos los tenants existentes

Revision ID: e5f2b8c1d94a
Revises: 4b7e9a2f1c38 (004_audit_log)
Create Date: 2026-06-07 12:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = 'e5f2b8c1d94a'
down_revision: Union[str, None] = '4b7e9a2f1c38'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---------------------------------------------------------------------- #
    # 1. Crear tabla carrera
    # ---------------------------------------------------------------------- #
    op.create_table(
        "carrera",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column("codigo", sa.String(50), nullable=False),
        sa.Column("nombre", sa.String(500), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("Activa", "Inactiva", name="carrera_estado", create_type=True),
            nullable=False,
            server_default="Activa",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_carrera_tenant_id", "carrera", ["tenant_id"])
    op.create_unique_constraint(
        "uq_carrera_tenant_codigo", "carrera", ["tenant_id", "codigo"]
    )

    # ---------------------------------------------------------------------- #
    # 2. Crear tabla cohorte
    # ---------------------------------------------------------------------- #
    op.create_table(
        "cohorte",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column(
            "carrera_id",
            UUID(as_uuid=True),
            sa.ForeignKey("carrera.id"),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("anio", sa.Integer, nullable=False),
        sa.Column("vig_desde", sa.Date, nullable=False),
        sa.Column("vig_hasta", sa.Date, nullable=True),
        sa.Column(
            "estado",
            sa.Enum("Activa", "Inactiva", name="cohorte_estado", create_type=True),
            nullable=False,
            server_default="Activa",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_cohorte_tenant_id", "cohorte", ["tenant_id"])
    op.create_index("ix_cohorte_carrera_id", "cohorte", ["carrera_id"])
    op.create_unique_constraint(
        "uq_cohorte_tenant_carrera_nombre",
        "cohorte",
        ["tenant_id", "carrera_id", "nombre"],
    )

    # ---------------------------------------------------------------------- #
    # 3. Crear tabla materia
    # ---------------------------------------------------------------------- #
    op.create_table(
        "materia",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column("codigo", sa.String(50), nullable=False),
        sa.Column("nombre", sa.String(500), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("Activa", "Inactiva", name="materia_estado", create_type=True),
            nullable=False,
            server_default="Activa",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_materia_tenant_id", "materia", ["tenant_id"])
    op.create_unique_constraint(
        "uq_materia_tenant_codigo", "materia", ["tenant_id", "codigo"]
    )

    # ---------------------------------------------------------------------- #
    # 4. Seed — permiso 'estructura:gestionar' (idempotente)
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
            "nombre": "estructura:gestionar",
            "desc": "Gestionar catálogo académico: carreras, cohortes y materias",
        },
    )

    # Recuperar el id real (puede ser distinto si ya existía el permiso)
    row = conn.execute(
        sa.text("SELECT id FROM permisos WHERE nombre = 'estructura:gestionar'")
    ).fetchone()
    if row is None:
        return
    actual_permiso_id = row[0]

    # ---------------------------------------------------------------------- #
    # 5. Seed — asignar estructura:gestionar al rol ADMIN de todos los tenants
    # ---------------------------------------------------------------------- #
    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()

    for (tenant_id,) in tenants:
        admin_row = conn.execute(
            sa.text(
                "SELECT id FROM roles "
                "WHERE tenant_id = :tid AND nombre = 'ADMIN' AND deleted_at IS NULL"
            ),
            {"tid": tenant_id},
        ).fetchone()

        if admin_row is None:
            continue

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
    # Orden inverso de FK: cohorte depende de carrera
    conn = op.get_bind()

    # Eliminar asignación del permiso a todos los roles ADMIN
    conn.execute(
        sa.text(
            "DELETE FROM rol_permiso WHERE permiso_id IN "
            "(SELECT id FROM permisos WHERE nombre = 'estructura:gestionar')"
        )
    )
    # Eliminar el permiso del catálogo
    conn.execute(
        sa.text("DELETE FROM permisos WHERE nombre = 'estructura:gestionar'")
    )

    # Eliminar tablas en orden inverso de dependencias FK
    op.drop_table("cohorte")
    op.drop_table("materia")
    op.drop_table("carrera")

    # Eliminar tipos enum de PostgreSQL
    op.execute("DROP TYPE IF EXISTS cohorte_estado")
    op.execute("DROP TYPE IF EXISTS materia_estado")
    op.execute("DROP TYPE IF EXISTS carrera_estado")
