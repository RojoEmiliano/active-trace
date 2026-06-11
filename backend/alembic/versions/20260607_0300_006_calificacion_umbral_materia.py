"""006_calificacion_umbral_materia — Tablas calificacion y umbral_materia (C-10).

Creates:
  - origen_calificacion: ENUM type (Importado | Manual)
  - calificacion: notas de alumnos por actividad con campo `aprobado` derivado
  - umbral_materia: umbral de aprobación por docente (asignacion_id) y materia
  - Composite index for efficient tenant-scoped queries on calificacion

Revision ID: b3d7e9f2c4a1
Revises: a9c2e4f7b1d5 (005_version_padron_entrada_padron)
Create Date: 2026-06-07 03:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision: str = "b3d7e9f2c4a1"
down_revision: Union[str, None] = "a9c2e4f7b1d5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # origin_calificacion ENUM is created automatically by SQLAlchemy's _on_table_create
    # event when op.create_table() runs — do NOT create it manually here.
    op.create_table(
        "calificacion",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("entrada_padron_id", UUID(as_uuid=True), sa.ForeignKey("entrada_padron.id"), nullable=True),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=False),
        sa.Column("asignacion_id", UUID(as_uuid=True), sa.ForeignKey("asignaciones.id"), nullable=False),
        sa.Column("actividad", sa.String(300), nullable=False),
        sa.Column("nota_numerica", sa.Numeric(8, 2), nullable=True),
        sa.Column("nota_textual", sa.String(200), nullable=True),
        sa.Column("aprobado", sa.Boolean, nullable=False),
        sa.Column(
            "origen",
            sa.Enum("Importado", "Manual", name="origen_calificacion"),
            nullable=False,
            server_default="Importado",
        ),
        sa.Column("importado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Calificaciones de alumnos por actividad, con aprobado derivado",
    )

    op.create_index(
        "ix_calificacion_tenant_mat_asig",
        "calificacion",
        ["tenant_id", "materia_id", "asignacion_id"],
    )
    op.create_index("ix_calificacion_entrada_padron", "calificacion", ["entrada_padron_id"])

    op.create_table(
        "umbral_materia",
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
        sa.Column("umbral_pct", sa.Integer, nullable=False, server_default="60"),
        sa.Column(
            "valores_aprobatorios",
            ARRAY(sa.String),
            nullable=False,
            server_default='{"Satisfactorio","Supera lo esperado"}',
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("tenant_id", "asignacion_id", name="uq_umbral_tenant_asignacion"),
        comment="Umbral de aprobación por docente y materia",
    )

    op.create_index("ix_umbral_materia_asignacion", "umbral_materia", ["asignacion_id"])


def downgrade() -> None:
    op.drop_index("ix_umbral_materia_asignacion", table_name="umbral_materia")
    op.drop_table("umbral_materia")

    op.drop_index("ix_calificacion_entrada_padron", table_name="calificacion")
    op.drop_index("ix_calificacion_tenant_mat_asig", table_name="calificacion")
    op.drop_table("calificacion")

    op.execute("DROP TYPE IF EXISTS origen_calificacion")
