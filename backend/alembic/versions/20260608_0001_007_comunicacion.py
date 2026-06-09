"""007_comunicacion — Tabla comunicaciones y ENUM comunicacion_estado (C-12).

Creates:
  - comunicacion_estado: ENUM (Pendiente | Enviando | Enviado | Fallido | Cancelado)
  - comunicaciones: cola de emails salientes a alumnos (E21)

Note: permisos comunicacion:enviar y comunicacion:aprobar ya existen en migration 003_rbac.

Revision ID: c7a3d5e2f901
Revises: b3d7e9f2c4a1 (006_calificacion_umbral_materia)
Create Date: 2026-06-08 00:01:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "c7a3d5e2f901"
down_revision: Union[str, None] = "b3d7e9f2c4a1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE comunicacion_estado AS ENUM "
        "('Pendiente', 'Enviando', 'Enviado', 'Fallido', 'Cancelado')"
    )

    op.create_table(
        "comunicaciones",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("enviado_por_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("destinatario", sa.String(512), nullable=False),
        sa.Column("asunto", sa.String(500), nullable=False),
        sa.Column("cuerpo", sa.Text, nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "Pendiente", "Enviando", "Enviado", "Fallido", "Cancelado",
                name="comunicacion_estado",
                create_type=False,
            ),
            nullable=False,
            server_default="Pendiente",
        ),
        sa.Column("lote_id", UUID(as_uuid=True), nullable=False),
        sa.Column("intentos", sa.Integer, nullable=False, server_default="0"),
        sa.Column("enviado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Cola de emails salientes a alumnos con estados RN-15",
    )

    op.create_index(
        "ix_comunicaciones_tenant_lote_estado",
        "comunicaciones",
        ["tenant_id", "lote_id", "estado"],
    )
    op.create_index(
        "ix_comunicaciones_enviado_por",
        "comunicaciones",
        ["enviado_por_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_comunicaciones_enviado_por", table_name="comunicaciones")
    op.drop_index("ix_comunicaciones_tenant_lote_estado", table_name="comunicaciones")
    op.drop_table("comunicaciones")
    op.execute("DROP TYPE IF EXISTS comunicacion_estado")
