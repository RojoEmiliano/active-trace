"""010_avisos_acknowledgment — Avisos institucionales y confirmaciones de lectura (C-15).

Creates:
  - aviso_alcance: ENUM (Global | PorMateria | PorCohorte | PorRol)
  - aviso_severidad: ENUM (Info | Advertencia | Critico)
  - aviso: aviso institucional multi-alcance con ventana de vigencia
  - acknowledgment_aviso: confirmaciones de lectura (acks) por usuario

Permisos RBAC nuevos (data migration):
  - avisos:publicar → COORDINADOR, ADMIN

Index:
  - ix_aviso_tenant_activo_vigencia: (tenant_id, activo, inicio_en, fin_en)
  - ix_acknowledgment_aviso_aviso_usuario: (aviso_id, usuario_id)

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6 (009_coloquios)
Create Date: 2026-06-08 03:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "f2a3b4c5d6e7"
down_revision: Union[str, None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Permisos nuevos del módulo
_PERMISOS_NUEVOS = [
    {"nombre": "avisos:publicar", "descripcion": "Publicar, editar y eliminar avisos institucionales"},
]

# Asignación de permisos a roles
_PERMISOS_POR_ROL = {
    "COORDINADOR": ["avisos:publicar"],
    "ADMIN":       ["avisos:publicar"],
}


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. ENUMs
    # ------------------------------------------------------------------
    op.execute(
        "CREATE TYPE aviso_alcance AS ENUM "
        "('Global', 'PorMateria', 'PorCohorte', 'PorRol')"
    )
    op.execute(
        "CREATE TYPE aviso_severidad AS ENUM "
        "('Info', 'Advertencia', 'Critico')"
    )

    # ------------------------------------------------------------------
    # 2. Tabla aviso
    # ------------------------------------------------------------------
    op.create_table(
        "aviso",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("titulo", sa.String(300), nullable=False),
        sa.Column("cuerpo", sa.Text, nullable=False),
        sa.Column(
            "alcance",
            sa.Enum(
                "Global", "PorMateria", "PorCohorte", "PorRol",
                name="aviso_alcance",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "severidad",
            sa.Enum(
                "Info", "Advertencia", "Critico",
                name="aviso_severidad",
                create_type=False,
            ),
            nullable=False,
            server_default="Info",
        ),
        sa.Column("materia_id", UUID(as_uuid=True), sa.ForeignKey("materia.id"), nullable=True),
        sa.Column("cohorte_id", UUID(as_uuid=True), sa.ForeignKey("cohorte.id"), nullable=True),
        sa.Column("rol_destino", sa.String(80), nullable=True),
        sa.Column("requiere_ack", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("orden", sa.Integer, nullable=False, server_default="0"),
        sa.Column("inicio_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fin_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activo", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Avisos institucionales multi-alcance con ventana de vigencia",
    )
    op.create_index(
        "ix_aviso_tenant_activo_vigencia",
        "aviso",
        ["tenant_id", "activo", "inicio_en", "fin_en"],
    )

    # ------------------------------------------------------------------
    # 3. Tabla acknowledgment_aviso
    # ------------------------------------------------------------------
    op.create_table(
        "acknowledgment_aviso",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("aviso_id", UUID(as_uuid=True), sa.ForeignKey("aviso.id"), nullable=False),
        sa.Column("usuario_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("confirmado_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint(
            "aviso_id", "usuario_id",
            name="uq_acknowledgment_aviso_aviso_usuario",
        ),
        comment="Confirmaciones de lectura de avisos por usuario (acks)",
    )
    op.create_index(
        "ix_acknowledgment_aviso_aviso_usuario",
        "acknowledgment_aviso",
        ["aviso_id", "usuario_id"],
    )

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
    op.drop_index("ix_acknowledgment_aviso_aviso_usuario", table_name="acknowledgment_aviso")
    op.drop_table("acknowledgment_aviso")

    op.drop_index("ix_aviso_tenant_activo_vigencia", table_name="aviso")
    op.drop_table("aviso")

    op.execute("DROP TYPE IF EXISTS aviso_alcance")
    op.execute("DROP TYPE IF EXISTS aviso_severidad")
