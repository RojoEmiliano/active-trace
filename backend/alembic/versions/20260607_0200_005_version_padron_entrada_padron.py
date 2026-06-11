"""005_version_padron_entrada_padron — Tablas version_padron y entrada_padron (C-09).

Creates:
  - version_padron: padrón versionado por (tenant_id, materia_id, cohorte_id)
  - entrada_padron: alumnos por versión del padrón (email cifrado, lookup hash)
  - Partial unique index uq_version_padron_activa: solo una versión activa por tripleta
  - Composite indexes for efficient tenant-scoped queries

Revision ID: a9c2e4f7b1d5
Revises: a3c7f1e8d02b (006_usuarios_y_asignaciones)
Create Date: 2026-06-07 02:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "a9c2e4f7b1d5"
down_revision: Union[str, None] = "a3c7f1e8d02b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "version_padron",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=False),
        sa.Column("cargado_por", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("cargado_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activa", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Versiones del padrón de alumnos por tenant/materia/cohorte",
    )

    op.create_index(
        "ix_version_padron_tenant_mat_coh",
        "version_padron",
        ["tenant_id", "materia_id", "cohorte_id"],
    )

    # Partial unique index: only one active version per (tenant, materia, cohorte)
    op.execute(
        """
        CREATE UNIQUE INDEX uq_version_padron_activa
        ON version_padron (tenant_id, materia_id, cohorte_id)
        WHERE activa = TRUE
        """
    )

    op.create_table(
        "entrada_padron",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("version_id", UUID(as_uuid=True), sa.ForeignKey("version_padron.id"), nullable=False),
        sa.Column("usuario_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("nombre", sa.String(200), nullable=False),
        sa.Column("apellidos", sa.String(200), nullable=False),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("email_lookup_hash", sa.String(64), nullable=False),
        sa.Column("comision", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Entradas del padrón de alumnos por versión",
    )

    op.create_index("ix_entrada_padron_version", "entrada_padron", ["version_id"])
    op.create_index(
        "ix_entrada_padron_tenant_hash",
        "entrada_padron",
        ["tenant_id", "email_lookup_hash"],
    )


def downgrade() -> None:
    op.drop_index("ix_entrada_padron_tenant_hash", table_name="entrada_padron")
    op.drop_index("ix_entrada_padron_version", table_name="entrada_padron")
    op.drop_table("entrada_padron")

    op.execute("DROP INDEX IF EXISTS uq_version_padron_activa")
    op.drop_index("ix_version_padron_tenant_mat_coh", table_name="version_padron")
    op.drop_table("version_padron")
