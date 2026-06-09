"""008_encuentros_guardias — Tablas slot_encuentro, instancia_encuentro, guardia (C-13).

Creates:
  - tipo_encuentro: ENUM (Sincrónico | Asincrónico)
  - modalidad_encuentro: ENUM (Virtual | Presencial)
  - estado_instancia: ENUM (Programado | Realizado | Cancelado)
  - slot_encuentro: plantilla de encuentro (recurrente o único)
  - instancia_encuentro: ocurrencia concreta de un encuentro
  - guardia: registro de guardia de atención de un tutor

Revision ID: d9e4f6a1b203
Revises: c7a3d5e2f901 (007_comunicacion)
Create Date: 2026-06-08 01:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "d9e4f6a1b203"
down_revision: Union[str, None] = "c7a3d5e2f901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- ENUMs ---
    op.execute(
        "CREATE TYPE tipo_encuentro AS ENUM "
        "('Sincrónico', 'Asincrónico')"
    )
    op.execute(
        "CREATE TYPE modalidad_encuentro AS ENUM "
        "('Virtual', 'Presencial')"
    )
    op.execute(
        "CREATE TYPE estado_instancia AS ENUM "
        "('Programado', 'Realizado', 'Cancelado')"
    )

    # --- slot_encuentro ---
    op.create_table(
        "slot_encuentro",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("asignacion_id", UUID(as_uuid=True), sa.ForeignKey("asignaciones.id"), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("Sincrónico", "Asincrónico", name="tipo_encuentro", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "modalidad",
            sa.Enum("Virtual", "Presencial", name="modalidad_encuentro", create_type=False),
            nullable=False,
        ),
        sa.Column("cant_semanas", sa.Integer, nullable=False),
        sa.Column("fecha_inicio", sa.Date, nullable=True),
        sa.Column("fecha_unica", sa.Date, nullable=True),
        sa.Column("duracion_minutos", sa.Integer, nullable=False),
        sa.Column("titulo", sa.String(500), nullable=False),
        sa.Column("meet_url", sa.String(2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Plantilla de encuentro recurrente o único",
    )
    op.create_index(
        "ix_slot_encuentro_tenant_asignacion",
        "slot_encuentro",
        ["tenant_id", "asignacion_id"],
    )

    # --- instancia_encuentro ---
    op.create_table(
        "instancia_encuentro",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("slot_id", UUID(as_uuid=True), sa.ForeignKey("slot_encuentro.id"), nullable=False),
        sa.Column("fecha_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("Programado", "Realizado", "Cancelado", name="estado_instancia", create_type=False),
            nullable=False,
            server_default="Programado",
        ),
        sa.Column("meet_url", sa.String(2000), nullable=True),
        sa.Column("video_url", sa.String(2000), nullable=True),
        sa.Column("comentario", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Ocurrencia concreta de un encuentro derivada de un slot",
    )
    op.create_index(
        "ix_instancia_encuentro_tenant_slot",
        "instancia_encuentro",
        ["tenant_id", "slot_id"],
    )
    op.create_index(
        "ix_instancia_encuentro_tenant_fecha",
        "instancia_encuentro",
        ["tenant_id", "fecha_hora"],
    )

    # --- guardia ---
    op.create_table(
        "guardia",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("asignacion_id", UUID(as_uuid=True), sa.ForeignKey("asignaciones.id"), nullable=False),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("carrera_id", UUID(as_uuid=True), sa.ForeignKey("carrera.id"), nullable=True),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=True),
        sa.Column("fecha_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duracion_minutos", sa.Integer, nullable=False),
        sa.Column("notas", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Registro de guardia de atención de un tutor",
    )
    op.create_index(
        "ix_guardia_tenant_asignacion",
        "guardia",
        ["tenant_id", "asignacion_id"],
    )
    op.create_index(
        "ix_guardia_tenant_fecha",
        "guardia",
        ["tenant_id", "fecha_hora"],
    )

    # --- RBAC: agregar permisos encuentros:ver y guardias:ver si no existen ---
    conn = op.get_bind()
    import uuid as _uuid

    for nombre, descripcion in [
        ("encuentros:ver", "Ver encuentros (coordinador/admin)"),
        ("guardias:ver", "Ver guardias (coordinador/admin)"),
    ]:
        pid = _uuid.uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO permisos (id, nombre, descripcion) "
                "VALUES (:id, :nombre, :desc) "
                "ON CONFLICT (nombre) DO NOTHING"
            ),
            {"id": pid, "nombre": nombre, "desc": descripcion},
        )

    # Asignar encuentros:ver a COORDINADOR y ADMIN roles (todos los tenants)
    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()
    for (tenant_id,) in tenants:
        for rol_nombre in ("COORDINADOR", "ADMIN"):
            for permiso_nombre in ("encuentros:ver", "guardias:ver"):
                row = conn.execute(
                    sa.text("SELECT id FROM roles WHERE tenant_id = :tid AND nombre = :nombre"),
                    {"tid": tenant_id, "nombre": rol_nombre},
                ).fetchone()
                if row is None:
                    continue
                rol_id = row[0]
                prow = conn.execute(
                    sa.text("SELECT id FROM permisos WHERE nombre = :nombre"),
                    {"nombre": permiso_nombre},
                ).fetchone()
                if prow is None:
                    continue
                permiso_id = prow[0]
                conn.execute(
                    sa.text(
                        "INSERT INTO rol_permiso (rol_id, permiso_id) "
                        "VALUES (:rol_id, :permiso_id) "
                        "ON CONFLICT DO NOTHING"
                    ),
                    {"rol_id": rol_id, "permiso_id": permiso_id},
                )


def downgrade() -> None:
    op.drop_index("ix_guardia_tenant_fecha", table_name="guardia")
    op.drop_index("ix_guardia_tenant_asignacion", table_name="guardia")
    op.drop_table("guardia")
    op.drop_index("ix_instancia_encuentro_tenant_fecha", table_name="instancia_encuentro")
    op.drop_index("ix_instancia_encuentro_tenant_slot", table_name="instancia_encuentro")
    op.drop_table("instancia_encuentro")
    op.drop_index("ix_slot_encuentro_tenant_asignacion", table_name="slot_encuentro")
    op.drop_table("slot_encuentro")
    op.execute("DROP TYPE IF EXISTS estado_instancia")
    op.execute("DROP TYPE IF EXISTS modalidad_encuentro")
    op.execute("DROP TYPE IF EXISTS tipo_encuentro")
