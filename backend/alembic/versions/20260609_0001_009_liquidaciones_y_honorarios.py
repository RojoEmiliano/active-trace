"""009_liquidaciones_y_honorarios — Tablas salario_base, salario_plus, liquidacion, factura (C-18).

Creates:
  - liquidacion_estado: ENUM (abierta | cerrada)
  - factura_estado: ENUM (pendiente | abonada)
  - salario_base: grilla salarial base por rol con vigencia temporal
  - salario_plus: plus por grupo/rol con vigencia temporal
  - liquidacion: resultado calculado por docente/cohorte/período (denormalizado)
  - factura: comprobante de honorarios de docentes facturantes

Revision ID: e5f7a9b3c124
Revises: d9e4f6a1b203 (008_encuentros_guardias)
Create Date: 2026-06-09 00:01:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "e5f7a9b3c124"
down_revision: Union[str, None] = "d9e4f6a1b203"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ENUMs (liquidacion_estado, factura_estado) created automatically by SQLAlchemy
    # _on_table_create when the first table using each type is created — do NOT create manually.

    # --- salario_base ---
    op.create_table(
        "salario_base",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("rol", sa.String(80), nullable=False),
        sa.Column("monto", sa.Numeric(12, 2), nullable=False),
        sa.Column("desde", sa.Date, nullable=False),
        sa.Column("hasta", sa.Date, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Grilla salarial: monto base por rol con vigencia temporal",
    )
    op.create_index(
        "ix_salario_base_tenant_rol_desde",
        "salario_base",
        ["tenant_id", "rol", "desde"],
    )

    # --- salario_plus ---
    op.create_table(
        "salario_plus",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("grupo", sa.String(120), nullable=False),
        sa.Column("rol", sa.String(80), nullable=False),
        sa.Column("descripcion", sa.String(300), nullable=True),
        sa.Column("monto", sa.Numeric(12, 2), nullable=False),
        sa.Column("desde", sa.Date, nullable=False),
        sa.Column("hasta", sa.Date, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Grilla salarial: plus por grupo/rol con vigencia temporal",
    )
    op.create_index(
        "ix_salario_plus_tenant_grupo_rol_desde",
        "salario_plus",
        ["tenant_id", "grupo", "rol", "desde"],
    )

    # --- liquidacion ---
    op.create_table(
        "liquidacion",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("usuario_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=False),
        sa.Column("periodo", sa.String(7), nullable=False),
        sa.Column("rol", sa.String(80), nullable=False),
        sa.Column("monto_base", sa.Numeric(12, 2), nullable=False),
        sa.Column("monto_plus", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "es_nexo",
            sa.Boolean,
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "excluido_por_factura",
            sa.Boolean,
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "estado",
            sa.Enum("abierta", "cerrada", name="liquidacion_estado", create_type=False),
            nullable=False,
            server_default="abierta",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id", "usuario_id", "cohorte_id", "periodo",
            name="uq_liquidacion_tenant_usuario_cohorte_periodo",
        ),
        comment="Liquidación calculada por docente/cohorte/período (inmutable al cerrar)",
    )
    op.create_index(
        "ix_liquidacion_tenant_cohorte_periodo",
        "liquidacion",
        ["tenant_id", "cohorte_id", "periodo"],
    )
    op.create_index(
        "ix_liquidacion_tenant_usuario_periodo",
        "liquidacion",
        ["tenant_id", "usuario_id", "periodo"],
    )

    # --- factura ---
    op.create_table(
        "factura",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("usuario_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("periodo", sa.String(7), nullable=False),
        sa.Column("detalle", sa.Text, nullable=False),
        sa.Column("referencia_archivo", sa.String(500), nullable=True),
        sa.Column("tamano_kb", sa.Numeric(10, 2), nullable=True),
        sa.Column("monto", sa.Numeric(12, 2), nullable=True),
        sa.Column(
            "estado",
            sa.Enum("pendiente", "abonada", name="factura_estado", create_type=False),
            nullable=False,
            server_default="pendiente",
        ),
        sa.Column("abonada_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Comprobantes de honorarios de docentes facturantes",
    )
    op.create_index(
        "ix_factura_tenant_usuario_periodo",
        "factura",
        ["tenant_id", "usuario_id", "periodo"],
    )
    op.create_index(
        "ix_factura_tenant_estado",
        "factura",
        ["tenant_id", "estado"],
    )


def downgrade() -> None:
    op.drop_table("factura")
    op.drop_table("liquidacion")
    op.drop_table("salario_plus")
    op.drop_table("salario_base")
    op.execute("DROP TYPE factura_estado")
    op.execute("DROP TYPE liquidacion_estado")
