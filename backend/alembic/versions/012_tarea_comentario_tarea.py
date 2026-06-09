"""012_tarea_comentario_tarea — Tablas de tareas internas y comentarios (C-16).

Creates:
  - tarea_estado: ENUM (Pendiente | En progreso | Resuelta | Cancelada)
  - tarea: tarea interna del tenant con máquina de estados
  - comentario_tarea: hilo append-only asociado a una tarea

Índices compuestos:
  - ix_tarea_tenant_asignado_a (tenant_id, asignado_a)
  - ix_tarea_tenant_estado (tenant_id, estado)
  - ix_tarea_tenant_materia (tenant_id, materia_id)

Permisos RBAC nuevos (data migration):
  - tareas:gestionar → TUTOR, PROFESOR, COORDINADOR, ADMIN

Revision ID: b3c4d5e6f7a8
Revises: a1b2c3d4e5f6 (011_programa_materia_fecha_academica)
Create Date: 2026-06-08 05:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "b3c4d5e6f7a8"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Permisos nuevos del módulo
_PERMISOS_NUEVOS = [
    {"nombre": "tareas:gestionar", "descripcion": "Gestionar tareas internas del tenant"},
]

# Asignación de permisos a roles
_PERMISOS_POR_ROL = {
    "TUTOR":        ["tareas:gestionar"],
    "PROFESOR":     ["tareas:gestionar"],
    "COORDINADOR":  ["tareas:gestionar"],
    "ADMIN":        ["tareas:gestionar"],
}


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. ENUM tarea_estado
    # ------------------------------------------------------------------
    op.execute(
        "CREATE TYPE tarea_estado AS ENUM "
        "('Pendiente', 'En progreso', 'Resuelta', 'Cancelada')"
    )

    # ------------------------------------------------------------------
    # 2. Tabla tarea
    # ------------------------------------------------------------------
    op.create_table(
        "tarea",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("titulo", sa.String(500), nullable=False),
        sa.Column("descripcion", sa.Text, nullable=True),
        sa.Column("asignado_a", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("asignado_por", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "Pendiente", "En progreso", "Resuelta", "Cancelada",
                name="tarea_estado",
                create_type=False,
            ),
            nullable=False,
            server_default="Pendiente",
        ),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=True),
        sa.Column("contexto_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Tareas internas del tenant con máquina de estados",
    )
    # Índices compuestos (D5 del design.md)
    op.create_index("ix_tarea_tenant_asignado_a", "tarea", ["tenant_id", "asignado_a"])
    op.create_index("ix_tarea_tenant_estado", "tarea", ["tenant_id", "estado"])
    op.create_index("ix_tarea_tenant_materia", "tarea", ["tenant_id", "materia_id"])

    # ------------------------------------------------------------------
    # 3. Tabla comentario_tarea
    # ------------------------------------------------------------------
    op.create_table(
        "comentario_tarea",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("tarea_id", UUID(as_uuid=True), sa.ForeignKey("tarea.id"), nullable=False),
        sa.Column("autor_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("texto", sa.Text, nullable=False),
        sa.Column("creado_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        comment="Comentarios append-only asociados a una tarea interna",
    )
    op.create_index("ix_comentario_tarea_tarea_id", "comentario_tarea", ["tarea_id"])
    op.create_index("ix_comentario_tarea_tenant", "comentario_tarea", ["tenant_id"])

    # ------------------------------------------------------------------
    # 4. Seed RBAC: permisos nuevos + asignación a roles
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
                    "SELECT id FROM roles WHERE tenant_id = :tid AND nombre = :nombre AND deleted_at IS NULL"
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
    # Eliminar en orden inverso respetando FKs
    op.drop_index("ix_comentario_tarea_tenant", table_name="comentario_tarea")
    op.drop_index("ix_comentario_tarea_tarea_id", table_name="comentario_tarea")
    op.drop_table("comentario_tarea")

    op.drop_index("ix_tarea_tenant_materia", table_name="tarea")
    op.drop_index("ix_tarea_tenant_estado", table_name="tarea")
    op.drop_index("ix_tarea_tenant_asignado_a", table_name="tarea")
    op.drop_table("tarea")

    op.execute("DROP TYPE IF EXISTS tarea_estado")
