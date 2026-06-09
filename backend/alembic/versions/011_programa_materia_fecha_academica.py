"""011_programa_materia_fecha_academica — Programas de materias y fechas académicas (C-17).

Creates:
  - tipo_fecha_academica: ENUM (Parcial | TP | Coloquio | Recuperatorio)
  - programa_materia: programa oficial de materia por tenant × materia × carrera × cohorte
  - fecha_academica: fechas evaluativas del calendario académico

Índices UNIQUE condicionales (WHERE deleted_at IS NULL):
  - uq_programa_materia_activo: (tenant_id, materia_id, carrera_id, cohorte_id)
  - uq_fecha_academica_activa: (tenant_id, materia_id, cohorte_id, tipo, numero)

Permisos RBAC nuevos (data migration):
  - estructura:gestionar → COORDINADOR, ADMIN (puede ya existir de C-06)
  (se inserta con ON CONFLICT DO NOTHING para idempotencia)

Revision ID: a1b2c3d4e5f6
Revises: f2a3b4c5d6e7 (010 — avisos / tareas, both have same revision ID)
Create Date: 2026-06-08 04:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f2a3b4c5d6e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Permisos del módulo — 'estructura:gestionar' puede existir desde C-06
_PERMISOS_NUEVOS = [
    {"nombre": "estructura:gestionar", "descripcion": "Gestionar estructura académica"},
]

# Asignación de permisos a roles (idempotente via ON CONFLICT DO NOTHING)
_PERMISOS_POR_ROL = {
    "COORDINADOR": ["estructura:gestionar"],
    "ADMIN":       ["estructura:gestionar"],
}


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. ENUM tipo_fecha_academica
    # ------------------------------------------------------------------
    op.execute(
        "CREATE TYPE tipo_fecha_academica AS ENUM "
        "('Parcial', 'TP', 'Coloquio', 'Recuperatorio')"
    )

    # ------------------------------------------------------------------
    # 2. Tabla programa_materia
    # ------------------------------------------------------------------
    op.create_table(
        "programa_materia",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("carrera_id", UUID(as_uuid=True), sa.ForeignKey("carrera.id"), nullable=False),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=False),
        sa.Column("titulo", sa.String(500), nullable=False),
        sa.Column("referencia_archivo", sa.Text, nullable=False),
        sa.Column("cargado_por", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("cargado_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Programa oficial de materia por combinación carrera × cohorte",
    )
    op.create_index(
        "ix_programa_materia_tenant_materia",
        "programa_materia",
        ["tenant_id", "materia_id"],
    )
    op.create_index(
        "ix_programa_materia_tenant_cohorte",
        "programa_materia",
        ["tenant_id", "cohorte_id"],
    )
    # Índice UNIQUE condicional: un solo programa activo por combinación
    op.execute(
        "CREATE UNIQUE INDEX uq_programa_materia_activo "
        "ON programa_materia (tenant_id, materia_id, carrera_id, cohorte_id) "
        "WHERE deleted_at IS NULL"
    )

    # ------------------------------------------------------------------
    # 3. Tabla fecha_academica
    # ------------------------------------------------------------------
    op.create_table(
        "fecha_academica",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "Parcial", "TP", "Coloquio", "Recuperatorio",
                name="tipo_fecha_academica",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("numero", sa.Integer, nullable=False),
        sa.Column("fecha", sa.Date, nullable=False),
        sa.Column("titulo", sa.String(500), nullable=False),
        sa.Column("descripcion", sa.Text, nullable=True),
        sa.Column("periodo", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Fechas evaluativas del calendario académico por tenant",
    )
    op.create_index(
        "ix_fecha_academica_tenant_materia",
        "fecha_academica",
        ["tenant_id", "materia_id"],
    )
    op.create_index(
        "ix_fecha_academica_tenant_cohorte",
        "fecha_academica",
        ["tenant_id", "cohorte_id"],
    )
    op.create_index(
        "ix_fecha_academica_tenant_fecha",
        "fecha_academica",
        ["tenant_id", "fecha"],
    )
    # Índice UNIQUE condicional: una sola instancia evaluativa activa por combinación
    op.execute(
        "CREATE UNIQUE INDEX uq_fecha_academica_activa "
        "ON fecha_academica (tenant_id, materia_id, cohorte_id, tipo, numero) "
        "WHERE deleted_at IS NULL"
    )

    # ------------------------------------------------------------------
    # 4. Seed RBAC: asegurar que estructura:gestionar tiene permisos
    #    asignados a COORDINADOR y ADMIN (idempotente)
    # ------------------------------------------------------------------
    conn = op.get_bind()

    permiso_ids: dict[str, uuid.UUID] = {}
    for p in _PERMISOS_NUEVOS:
        pid = uuid.uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO permisos (id, nombre, descripcion) "
                "VALUES (:id, :nombre, :desc) "
                "ON CONFLICT (nombre) DO NOTHING"
            ),
            {"id": pid, "nombre": p["nombre"], "desc": p["descripcion"]},
        )
        row = conn.execute(
            sa.text("SELECT id FROM permisos WHERE nombre = :nombre"),
            {"nombre": p["nombre"]},
        ).fetchone()
        permiso_ids[p["nombre"]] = row[0]

    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()
    for (tenant_id,) in tenants:
        for nombre_rol, permisos_del_rol in _PERMISOS_POR_ROL.items():
            row = conn.execute(
                sa.text(
                    "SELECT id FROM roles "
                    "WHERE tenant_id = :tid AND nombre = :nombre AND deleted_at IS NULL"
                ),
                {"tid": tenant_id, "nombre": nombre_rol},
            ).fetchone()
            if row is None:
                continue
            rol_id = row[0]
            for nombre_permiso in permisos_del_rol:
                pid = permiso_ids[nombre_permiso]
                conn.execute(
                    sa.text(
                        "INSERT INTO rol_permiso (rol_id, permiso_id) "
                        "VALUES (:rid, :pid) "
                        "ON CONFLICT DO NOTHING"
                    ),
                    {"rid": rol_id, "pid": pid},
                )


def downgrade() -> None:
    # Eliminar en orden inverso
    op.execute("DROP INDEX IF EXISTS uq_fecha_academica_activa")
    op.drop_index("ix_fecha_academica_tenant_fecha", table_name="fecha_academica")
    op.drop_index("ix_fecha_academica_tenant_cohorte", table_name="fecha_academica")
    op.drop_index("ix_fecha_academica_tenant_materia", table_name="fecha_academica")
    op.drop_table("fecha_academica")

    op.execute("DROP INDEX IF EXISTS uq_programa_materia_activo")
    op.drop_index("ix_programa_materia_tenant_cohorte", table_name="programa_materia")
    op.drop_index("ix_programa_materia_tenant_materia", table_name="programa_materia")
    op.drop_table("programa_materia")

    op.execute("DROP TYPE IF EXISTS tipo_fecha_academica")
