"""003_rbac — Create RBAC tables and seed base permission matrix (C-04).

Creates:
  - permisos: catálogo global de permisos 'modulo:accion'
  - roles: catálogo de roles per-tenant (con tenant_id)
  - rol_permiso: asociación m:n Rol <-> Permiso

Seed (idempotente con ON CONFLICT DO NOTHING):
  - Catálogo completo de permisos del sistema (matriz §3.3)
  - 7 roles del dominio por cada tenant existente
  - Asignaciones RolPermiso según la matriz base de 03_actores_y_roles.md §3.3

Revision ID: c3f84a9d1e02
Revises: 17f61069e867 (002_auth)
Create Date: 2026-06-06 03:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


# revision identifiers, used by Alembic.
revision: str = 'c3f84a9d1e02'
down_revision: Union[str, None] = '17f61069e867'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ---------------------------------------------------------------------------
# Catálogo de permisos — derivado de 03_actores_y_roles.md §3.3
# ---------------------------------------------------------------------------

PERMISOS: list[dict] = [
    # Académico — alumnos
    {"nombre": "academico:ver_propio",      "descripcion": "Ver estado académico propio"},
    {"nombre": "evaluacion:reservar",       "descripcion": "Reservar instancia de evaluación"},
    # Transversal
    {"nombre": "avisos:confirmar",          "descripcion": "Confirmar avisos (acknowledgment)"},
    # Calificaciones
    {"nombre": "calificaciones:importar",   "descripcion": "Importar calificaciones"},
    # Atrasados / entregas
    {"nombre": "atrasados:ver",             "descripcion": "Ver alumnos atrasados"},
    {"nombre": "entregas:ver",              "descripcion": "Detectar entregas sin corregir"},
    # Comunicaciones
    {"nombre": "comunicacion:enviar",       "descripcion": "Enviar comunicaciones a alumnos"},
    {"nombre": "comunicacion:aprobar",      "descripcion": "Aprobar comunicaciones masivas"},
    # Encuentros / guardias
    {"nombre": "encuentros:gestionar",      "descripcion": "Gestionar encuentros"},
    {"nombre": "guardias:registrar",        "descripcion": "Registrar guardias"},
    # Tareas internas
    {"nombre": "tareas:gestionar",          "descripcion": "Gestionar tareas internas"},
    # Avisos
    {"nombre": "avisos:publicar",           "descripcion": "Publicar avisos"},
    # Equipos docentes
    {"nombre": "equipos:asignar",           "descripcion": "Gestionar equipos docentes (asignaciones)"},
    # Estructura académica
    {"nombre": "estructura:gestionar",      "descripcion": "Gestionar estructura académica (carreras, cohortes, materias)"},
    # Usuarios
    {"nombre": "usuarios:gestionar",        "descripcion": "Gestionar usuarios del tenant"},
    # Auditoría
    {"nombre": "auditoria:ver",             "descripcion": "Ver auditoría"},
    # Finanzas
    {"nombre": "liquidaciones:operar",      "descripcion": "Operar grilla salarial"},
    {"nombre": "liquidaciones:cerrar",      "descripcion": "Calcular / cerrar liquidaciones"},
    {"nombre": "facturas:gestionar",        "descripcion": "Gestionar facturas"},
    # Configuración tenant
    {"nombre": "tenant:configurar",         "descripcion": "Configurar el tenant"},
    # RBAC admin
    {"nombre": "rbac:admin",                "descripcion": "Administrar roles y permisos del tenant"},
    # Impersonación
    {"nombre": "impersonacion:usar",        "descripcion": "Impersonar usuarios (soporte/admin)"},
]

ROLES_DOMINIO: list[str] = [
    "ALUMNO",
    "TUTOR",
    "PROFESOR",
    "COORDINADOR",
    "NEXO",
    "ADMIN",
    "FINANZAS",
]

# Matriz base: rol -> lista de permisos (nombre)
# Fuente: 03_actores_y_roles.md §3.3
# (propio) es semántica de Service layer — el guard usa el permiso base
MATRIZ: dict[str, list[str]] = {
    "ALUMNO": [
        "academico:ver_propio",
        "evaluacion:reservar",
        "avisos:confirmar",
    ],
    "TUTOR": [
        "avisos:confirmar",
        "atrasados:ver",
        "entregas:ver",
        "encuentros:gestionar",
        "guardias:registrar",
    ],
    "PROFESOR": [
        "avisos:confirmar",
        "calificaciones:importar",
        "atrasados:ver",
        "entregas:ver",
        "comunicacion:enviar",
        "encuentros:gestionar",
        "guardias:registrar",
        "tareas:gestionar",
    ],
    "COORDINADOR": [
        "avisos:confirmar",
        "calificaciones:importar",
        "atrasados:ver",
        "entregas:ver",
        "comunicacion:enviar",
        "comunicacion:aprobar",
        "encuentros:gestionar",
        "guardias:registrar",
        "tareas:gestionar",
        "avisos:publicar",
        "equipos:asignar",
        "auditoria:ver",
    ],
    "NEXO": [
        # OQ-RBAC-1: permisos mínimos hasta cerrar PA-25
        "avisos:confirmar",
        "auditoria:ver",
    ],
    "ADMIN": [
        "avisos:confirmar",
        "calificaciones:importar",
        "atrasados:ver",
        "entregas:ver",
        "comunicacion:enviar",
        "comunicacion:aprobar",
        "encuentros:gestionar",
        "guardias:registrar",
        "tareas:gestionar",
        "avisos:publicar",
        "equipos:asignar",
        "estructura:gestionar",
        "usuarios:gestionar",
        "auditoria:ver",
        "tenant:configurar",
        "rbac:admin",
        "impersonacion:usar",
    ],
    "FINANZAS": [
        "avisos:confirmar",
        "auditoria:ver",
        "liquidaciones:operar",
        "liquidaciones:cerrar",
        "facturas:gestionar",
    ],
}


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # 1. Crear tabla permisos (catálogo global)
    # ------------------------------------------------------------------ #
    op.create_table(
        "permisos",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("descripcion", sa.String(500), nullable=True),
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
        sa.UniqueConstraint("nombre", name="uq_permisos_nombre"),
    )

    # ------------------------------------------------------------------ #
    # 2. Crear tabla roles (per-tenant, con soft-delete)
    # ------------------------------------------------------------------ #
    op.create_table(
        "roles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.Column("descripcion", sa.String(500), nullable=True),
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
        sa.UniqueConstraint("tenant_id", "nombre", name="uq_roles_tenant_nombre"),
    )
    op.create_index("ix_roles_tenant_id", "roles", ["tenant_id"])

    # ------------------------------------------------------------------ #
    # 3. Crear tabla rol_permiso (asociación m:n)
    # ------------------------------------------------------------------ #
    op.create_table(
        "rol_permiso",
        sa.Column(
            "rol_id",
            UUID(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permiso_id",
            UUID(as_uuid=True),
            sa.ForeignKey("permisos.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_rol_permiso_rol_id", "rol_permiso", ["rol_id"])
    op.create_index("ix_rol_permiso_permiso_id", "rol_permiso", ["permiso_id"])

    # ------------------------------------------------------------------ #
    # 4. Crear tabla usuario_roles (asignación directa C-04, sin vigencia)
    # En C-07 se migrará a Asignacion con fechas desde/hasta.
    # ------------------------------------------------------------------ #
    op.create_table(
        "usuario_roles",
        sa.Column(
            "usuario_id",
            UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "rol_id",
            UUID(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_usuario_roles_usuario_id", "usuario_roles", ["usuario_id"])
    op.create_index("ix_usuario_roles_rol_id", "usuario_roles", ["rol_id"])

    # ------------------------------------------------------------------ #
    # 6. Seed — catálogo de permisos (idempotente)
    # ------------------------------------------------------------------ #
    conn = op.get_bind()

    permiso_ids: dict[str, uuid.UUID] = {}
    for p in PERMISOS:
        pid = uuid.uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO permisos (id, nombre, descripcion) "
                "VALUES (:id, :nombre, :desc) "
                "ON CONFLICT (nombre) DO NOTHING"
            ),
            {"id": pid, "nombre": p["nombre"], "desc": p["descripcion"]},
        )
        # Recover the actual id (may differ if row already existed)
        row = conn.execute(
            sa.text("SELECT id FROM permisos WHERE nombre = :nombre"),
            {"nombre": p["nombre"]},
        ).fetchone()
        permiso_ids[p["nombre"]] = row[0]

    # ------------------------------------------------------------------ #
    # 7. Seed — roles del dominio por cada tenant existente
    # ------------------------------------------------------------------ #
    tenants = conn.execute(sa.text("SELECT id FROM tenants")).fetchall()

    for (tenant_id,) in tenants:
        rol_ids: dict[str, uuid.UUID] = {}

        for nombre_rol in ROLES_DOMINIO:
            rid = uuid.uuid4()
            conn.execute(
                sa.text(
                    "INSERT INTO roles (id, tenant_id, nombre) "
                    "VALUES (:id, :tenant_id, :nombre) "
                    "ON CONFLICT (tenant_id, nombre) DO NOTHING"
                ),
                {"id": rid, "tenant_id": tenant_id, "nombre": nombre_rol},
            )
            row = conn.execute(
                sa.text(
                    "SELECT id FROM roles WHERE tenant_id = :tid AND nombre = :nombre AND deleted_at IS NULL"
                ),
                {"tid": tenant_id, "nombre": nombre_rol},
            ).fetchone()
            rol_ids[nombre_rol] = row[0]

        # ---------------------------------------------------------------- #
        # 8. Seed — RolPermiso según la matriz base
        # ---------------------------------------------------------------- #
        for nombre_rol, permisos_del_rol in MATRIZ.items():
            rid = rol_ids[nombre_rol]
            for nombre_permiso in permisos_del_rol:
                pid = permiso_ids[nombre_permiso]
                conn.execute(
                    sa.text(
                        "INSERT INTO rol_permiso (rol_id, permiso_id) "
                        "VALUES (:rid, :pid) "
                        "ON CONFLICT DO NOTHING"
                    ),
                    {"rid": rid, "pid": pid},
                )


def downgrade() -> None:
    op.drop_index("ix_usuario_roles_rol_id", table_name="usuario_roles")
    op.drop_index("ix_usuario_roles_usuario_id", table_name="usuario_roles")
    op.drop_table("usuario_roles")
    op.drop_index("ix_rol_permiso_permiso_id", table_name="rol_permiso")
    op.drop_index("ix_rol_permiso_rol_id", table_name="rol_permiso")
    op.drop_table("rol_permiso")
    op.drop_index("ix_roles_tenant_id", table_name="roles")
    op.drop_table("roles")
    op.drop_table("permisos")
