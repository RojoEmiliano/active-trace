"""009_coloquios — Tablas de evaluaciones y coloquios (C-14).

Creates:
  - evaluacion_tipo: ENUM (Parcial | TP | Coloquio | Recuperatorio)
  - reserva_estado: ENUM (Activa | Cancelada)
  - evaluacion: convocatoria de evaluación oral
  - evaluacion_alumno: tabla asociativa alumnos habilitados (M:N)
  - reserva_evaluacion: reserva de turno por ALUMNO con control de cupos
  - resultado_evaluacion: nota final registrada por COORDINADOR/ADMIN

Permisos RBAC nuevos (data migration):
  - coloquios:gestionar → COORDINADOR, ADMIN
  - coloquios:reservar  → ALUMNO

Revision ID: e1f2a3b4c5d6
Revises: d9e4f6a1b203 (008_encuentros_guardias)
Create Date: 2026-06-08 02:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, None] = "d9e4f6a1b203"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Permisos nuevos del módulo
_PERMISOS_NUEVOS = [
    {"nombre": "coloquios:gestionar", "descripcion": "Gestionar convocatorias de coloquio"},
    {"nombre": "coloquios:reservar",  "descripcion": "Reservar turno en convocatoria de coloquio"},
]

# Asignación de permisos a roles
_PERMISOS_POR_ROL = {
    "COORDINADOR": ["coloquios:gestionar"],
    "ADMIN":       ["coloquios:gestionar"],
    "ALUMNO":      ["coloquios:reservar"],
}


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. ENUMs
    # ------------------------------------------------------------------
    op.execute(
        "CREATE TYPE evaluacion_tipo AS ENUM "
        "('Parcial', 'TP', 'Coloquio', 'Recuperatorio')"
    )
    op.execute(
        "CREATE TYPE reserva_estado AS ENUM "
        "('Activa', 'Cancelada')"
    )

    # ------------------------------------------------------------------
    # 2. Tabla evaluacion
    # ------------------------------------------------------------------
    op.create_table(
        "evaluacion",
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
                name="evaluacion_tipo",
                create_type=False,
            ),
            nullable=False,
            server_default="Coloquio",
        ),
        sa.Column("instancia", sa.String(200), nullable=False),
        sa.Column("dias_disponibles", sa.Integer, nullable=False),
        sa.Column("fecha_inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cupos_por_dia", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Convocatorias de evaluación oral del tenant",
    )
    op.create_index("ix_evaluacion_tenant_materia", "evaluacion", ["tenant_id", "materia_id"])
    op.create_index("ix_evaluacion_tenant_cohorte", "evaluacion", ["tenant_id", "cohorte_id"])

    # ------------------------------------------------------------------
    # 3. Tabla evaluacion_alumno (tabla asociativa)
    # ------------------------------------------------------------------
    op.create_table(
        "evaluacion_alumno",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("evaluacion_id", UUID(as_uuid=True), sa.ForeignKey("evaluacion.id"), nullable=False),
        sa.Column("alumno_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("evaluacion_id", "alumno_id", name="uq_evaluacion_alumno_evaluacion_alumno"),
        comment="Alumnos habilitados a una convocatoria de evaluación",
    )
    op.create_index("ix_evaluacion_alumno_evaluacion", "evaluacion_alumno", ["evaluacion_id"])
    op.create_index("ix_evaluacion_alumno_alumno", "evaluacion_alumno", ["alumno_id"])

    # ------------------------------------------------------------------
    # 4. Tabla reserva_evaluacion
    # ------------------------------------------------------------------
    op.create_table(
        "reserva_evaluacion",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("evaluacion_id", UUID(as_uuid=True), sa.ForeignKey("evaluacion.id"), nullable=False),
        sa.Column("alumno_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("fecha_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("Activa", "Cancelada", name="reserva_estado", create_type=False),
            nullable=False,
            server_default="Activa",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        comment="Reservas de turno de alumnos para convocatorias de evaluación",
    )
    op.create_index("ix_reserva_evaluacion_evaluacion", "reserva_evaluacion", ["evaluacion_id"])
    op.create_index("ix_reserva_evaluacion_alumno", "reserva_evaluacion", ["alumno_id"])
    op.create_index(
        "ix_reserva_evaluacion_tenant_estado",
        "reserva_evaluacion",
        ["tenant_id", "estado"],
    )

    # ------------------------------------------------------------------
    # 5. Tabla resultado_evaluacion
    # ------------------------------------------------------------------
    op.create_table(
        "resultado_evaluacion",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("evaluacion_id", UUID(as_uuid=True), sa.ForeignKey("evaluacion.id"), nullable=False),
        sa.Column("alumno_id", UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("nota_final", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("alumno_id", "evaluacion_id", name="uq_resultado_alumno_evaluacion"),
        comment="Resultados finales de evaluaciones por alumno y convocatoria",
    )
    op.create_index("ix_resultado_evaluacion_evaluacion", "resultado_evaluacion", ["evaluacion_id"])
    op.create_index("ix_resultado_evaluacion_alumno", "resultado_evaluacion", ["alumno_id"])

    # ------------------------------------------------------------------
    # 6. Seed RBAC: permisos nuevos + asignación a roles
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
    op.drop_index("ix_resultado_evaluacion_alumno", table_name="resultado_evaluacion")
    op.drop_index("ix_resultado_evaluacion_evaluacion", table_name="resultado_evaluacion")
    op.drop_table("resultado_evaluacion")

    op.drop_index("ix_reserva_evaluacion_tenant_estado", table_name="reserva_evaluacion")
    op.drop_index("ix_reserva_evaluacion_alumno", table_name="reserva_evaluacion")
    op.drop_index("ix_reserva_evaluacion_evaluacion", table_name="reserva_evaluacion")
    op.drop_table("reserva_evaluacion")

    op.drop_index("ix_evaluacion_alumno_alumno", table_name="evaluacion_alumno")
    op.drop_index("ix_evaluacion_alumno_evaluacion", table_name="evaluacion_alumno")
    op.drop_table("evaluacion_alumno")

    op.drop_index("ix_evaluacion_tenant_cohorte", table_name="evaluacion")
    op.drop_index("ix_evaluacion_tenant_materia", table_name="evaluacion")
    op.drop_table("evaluacion")

    op.execute("DROP TYPE IF EXISTS reserva_estado")
    op.execute("DROP TYPE IF EXISTS evaluacion_tipo")
