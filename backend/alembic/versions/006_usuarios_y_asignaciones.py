"""006_usuarios_y_asignaciones — Extiende usuarios con identidad/PII y crea asignaciones (C-07).

Changes:
  - ALTER TABLE usuarios: agrega campos de identidad (nombre, apellidos, etc.)
    y PII (dni, cuil, cbu, alias_cbu — AES-256-GCM via EncryptedString)
  - CREATE TABLE asignaciones: usuario ↔ rol ↔ contexto con vigencia temporal
  - Migra usuario_roles → asignaciones (re-seed de ADMIN existentes)
  - Seed permisos: 'usuarios:gestionar', 'equipos:asignar'
  - Seed rol_permisos: ADMIN → usuarios:gestionar, ADMIN+COORDINADOR → equipos:asignar

Revision ID: a3c7f1e8d02b
Revises: e5f2b8c1d94a (005_estructura_academica)
Create Date: 2026-06-07 14:00:00.000000+00:00
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision: str = 'a3c7f1e8d02b'
down_revision: Union[str, None] = 'e5f2b8c1d94a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---------------------------------------------------------------------- #
    # 1. Extender tabla usuarios con campos de identidad y PII
    # ---------------------------------------------------------------------- #
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE usuario_estado AS ENUM ('Activo', 'Inactivo');
        EXCEPTION WHEN duplicate_object THEN null;
        END $$;
    """)

    op.add_column("usuarios", sa.Column("nombre", sa.String(200), nullable=True))
    op.add_column("usuarios", sa.Column("apellidos", sa.String(200), nullable=True))
    op.add_column("usuarios", sa.Column("banco", sa.String(200), nullable=True))
    op.add_column("usuarios", sa.Column("regional", sa.String(200), nullable=True))
    op.add_column("usuarios", sa.Column("legajo", sa.String(100), nullable=True))
    op.add_column("usuarios", sa.Column("legajo_profesional", sa.String(100), nullable=True))
    op.add_column(
        "usuarios",
        sa.Column("facturador", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "estado",
            sa.Enum("Activo", "Inactivo", name="usuario_estado", create_type=False),
            nullable=False,
            server_default="Activo",
        ),
    )
    # PII columns — stored as AES-256-GCM ciphertext (TEXT); EncryptedString on ORM layer
    op.add_column("usuarios", sa.Column("dni", sa.Text(), nullable=True))
    op.add_column("usuarios", sa.Column("cuil", sa.Text(), nullable=True))
    op.add_column("usuarios", sa.Column("cbu", sa.Text(), nullable=True))
    op.add_column("usuarios", sa.Column("alias_cbu", sa.Text(), nullable=True))

    # ---------------------------------------------------------------------- #
    # 2. Crear tabla asignaciones
    # ---------------------------------------------------------------------- #
    op.create_table(
        "asignaciones",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id", UUID(as_uuid=True),
            sa.ForeignKey("tenants.id"), nullable=False,
        ),
        sa.Column(
            "usuario_id", UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id"), nullable=False,
        ),
        sa.Column(
            "rol_id", UUID(as_uuid=True),
            sa.ForeignKey("roles.id"), nullable=False,
        ),
        sa.Column(
            "materia_id", UUID(as_uuid=True),
            sa.ForeignKey("materia.id"), nullable=True,
        ),
        sa.Column(
            "carrera_id", UUID(as_uuid=True),
            sa.ForeignKey("carrera.id"), nullable=True,
        ),
        sa.Column(
            "cohorte_id", UUID(as_uuid=True),
            sa.ForeignKey("cohorte.id"), nullable=True,
        ),
        sa.Column(
            "comisiones", ARRAY(sa.String()),
            nullable=False, server_default="{}",
        ),
        sa.Column(
            "responsable_id", UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id"), nullable=True,
        ),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        comment="Asignación usuario ↔ rol ↔ contexto académico con vigencia temporal",
    )
    op.create_index("ix_asignaciones_tenant_usuario", "asignaciones", ["tenant_id", "usuario_id"])
    op.create_index("ix_asignaciones_tenant_rol", "asignaciones", ["tenant_id", "rol_id"])
    op.create_index("ix_asignaciones_tenant_materia", "asignaciones", ["tenant_id", "materia_id"])
    op.create_index("ix_asignaciones_tenant_id", "asignaciones", ["tenant_id"])

    # ---------------------------------------------------------------------- #
    # 3. Re-seed ADMIN desde usuario_roles → asignaciones (preservar acceso)
    # ---------------------------------------------------------------------- #
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            """
            SELECT ur.usuario_id, ur.rol_id, u.tenant_id
            FROM usuario_roles ur
            JOIN roles r ON r.id = ur.rol_id
            JOIN usuarios u ON u.id = ur.usuario_id
            WHERE r.nombre = 'ADMIN'
              AND r.deleted_at IS NULL
              AND u.deleted_at IS NULL
            """
        )
    ).fetchall()

    for row in rows:
        conn.execute(
            sa.text(
                """
                INSERT INTO asignaciones
                  (id, tenant_id, usuario_id, rol_id, comisiones, desde, created_at, updated_at)
                VALUES
                  (:id, :tenant_id, :usuario_id, :rol_id, '{}', CURRENT_DATE, now(), now())
                ON CONFLICT DO NOTHING
                """
            ),
            {
                "id": str(uuid.uuid4()),
                "tenant_id": str(row[2]),
                "usuario_id": str(row[0]),
                "rol_id": str(row[1]),
            },
        )

    # ---------------------------------------------------------------------- #
    # 4. Seed permisos: usuarios:gestionar, equipos:asignar
    # ---------------------------------------------------------------------- #
    for nombre in ("usuarios:gestionar", "equipos:asignar"):
        conn.execute(
            sa.text(
                "INSERT INTO permisos (id, nombre) VALUES (:id, :nombre) "
                "ON CONFLICT (nombre) DO NOTHING"
            ),
            {"id": str(uuid.uuid4()), "nombre": nombre},
        )

    # ---------------------------------------------------------------------- #
    # 5. Seed rol_permisos: ADMIN → ambos; COORDINADOR → equipos:asignar
    # ---------------------------------------------------------------------- #
    permisos = {
        row[0]: row[1]
        for row in conn.execute(
            sa.text(
                "SELECT nombre, id FROM permisos "
                "WHERE nombre IN ('usuarios:gestionar', 'equipos:asignar')"
            )
        ).fetchall()
    }

    roles_rows = conn.execute(
        sa.text(
            "SELECT id, nombre FROM roles "
            "WHERE nombre IN ('ADMIN', 'COORDINADOR') AND deleted_at IS NULL"
        )
    ).fetchall()

    for rol_id, rol_nombre in roles_rows:
        if rol_nombre == "ADMIN":
            targets = ["usuarios:gestionar", "equipos:asignar"]
        else:  # COORDINADOR
            targets = ["equipos:asignar"]

        for perm_nombre in targets:
            perm_id = permisos.get(perm_nombre)
            if perm_id:
                conn.execute(
                    sa.text(
                        "INSERT INTO rol_permiso (rol_id, permiso_id) "
                        "VALUES (:rol_id, :permiso_id) ON CONFLICT DO NOTHING"
                    ),
                    {"rol_id": str(rol_id), "permiso_id": str(perm_id)},
                )


def downgrade() -> None:
    conn = op.get_bind()

    # Eliminar permisos seeded (y sus rol_permisos en cascada si hay FK)
    for nombre in ("usuarios:gestionar", "equipos:asignar"):
        perm_row = conn.execute(
            sa.text("SELECT id FROM permisos WHERE nombre = :n"), {"n": nombre}
        ).fetchone()
        if perm_row:
            conn.execute(
                sa.text("DELETE FROM rol_permiso WHERE permiso_id = :pid"),
                {"pid": str(perm_row[0])},
            )
            conn.execute(
                sa.text("DELETE FROM permisos WHERE id = :pid"),
                {"pid": str(perm_row[0])},
            )

    # Drop tabla asignaciones
    op.drop_index("ix_asignaciones_tenant_materia", table_name="asignaciones")
    op.drop_index("ix_asignaciones_tenant_rol", table_name="asignaciones")
    op.drop_index("ix_asignaciones_tenant_usuario", table_name="asignaciones")
    op.drop_index("ix_asignaciones_tenant_id", table_name="asignaciones")
    op.drop_table("asignaciones")

    # Eliminar columnas nuevas de usuarios
    for col in ("dni", "cuil", "cbu", "alias_cbu", "nombre", "apellidos",
                "banco", "regional", "legajo", "legajo_profesional", "facturador", "estado"):
        op.drop_column("usuarios", col)

    op.execute("DROP TYPE IF EXISTS usuario_estado")
