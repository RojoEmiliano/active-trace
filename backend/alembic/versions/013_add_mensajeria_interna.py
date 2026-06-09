"""013_add_mensajeria_interna — Tablas de mensajería interna (C-20).

Creates:
  - hilos_mensaje: hilo de conversación entre usuarios del tenant
  - mensajes_internos: mensajes individuales dentro de un hilo
  - participantes_hilo: relación N:N hilo <-> usuario

Índices:
  - ix_hilos_mensaje_tenant_id
  - ix_mensajes_internos_hilo_id
  - ix_mensajes_internos_tenant_id
  - ix_participantes_hilo_tenant_id

Revision ID: c1d2e3f4a5b6
Revises: c19a0001b002 (013_auditoria_panel_seed)
Create Date: 2026-06-09 00:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "c1d2e3f4a5b6"
down_revision: Union[str, None] = "c19a0001b002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Tabla hilos_mensaje
    # ------------------------------------------------------------------
    op.create_table(
        "hilos_mensaje",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("asunto", sa.String(500), nullable=False),
        sa.Column("creado_por", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("cerrado", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Hilos de mensajería interna entre usuarios del tenant",
    )
    op.create_index("ix_hilos_mensaje_tenant_id", "hilos_mensaje", ["tenant_id"])

    # ------------------------------------------------------------------
    # 2. Tabla mensajes_internos
    # ------------------------------------------------------------------
    op.create_table(
        "mensajes_internos",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("hilo_id", UUID(as_uuid=True), sa.ForeignKey("hilos_mensaje.id"), nullable=False),
        sa.Column("autor_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("cuerpo", sa.Text, nullable=False),
        sa.Column("leido_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Mensajes individuales dentro de un hilo de mensajería interna",
    )
    op.create_index("ix_mensajes_internos_hilo_id", "mensajes_internos", ["hilo_id"])
    op.create_index("ix_mensajes_internos_tenant_id", "mensajes_internos", ["tenant_id"])

    # ------------------------------------------------------------------
    # 3. Tabla participantes_hilo
    # ------------------------------------------------------------------
    op.create_table(
        "participantes_hilo",
        sa.Column("hilo_id", UUID(as_uuid=True), sa.ForeignKey("hilos_mensaje.id"), primary_key=True, nullable=False),
        sa.Column("usuario_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.UniqueConstraint("hilo_id", "usuario_id", name="uq_participante_hilo_hilo_usuario"),
        comment="Relación N:N entre hilos y usuarios participantes",
    )
    op.create_index("ix_participantes_hilo_tenant_id", "participantes_hilo", ["tenant_id"])


def downgrade() -> None:
    # Eliminar en orden inverso respetando FKs
    op.drop_index("ix_participantes_hilo_tenant_id", table_name="participantes_hilo")
    op.drop_table("participantes_hilo")

    op.drop_index("ix_mensajes_internos_tenant_id", table_name="mensajes_internos")
    op.drop_index("ix_mensajes_internos_hilo_id", table_name="mensajes_internos")
    op.drop_table("mensajes_internos")

    op.drop_index("ix_hilos_mensaje_tenant_id", table_name="hilos_mensaje")
    op.drop_table("hilos_mensaje")
