"""019 — Seed de usuarios de desarrollo/testing.

Crea 8 usuarios con roles para poder testear todos los flujos
sin necesidad de crearlos manualmente desde la UI.

Contraseña de todos los usuarios: Admin1234!

  admin@utn.edu           → ADMIN
  coordinador@utn.edu     → COORDINADOR  (Carlos Martinez)
  finanzas@utn.edu        → FINANZAS     (Luis Perez)
  profesor@utn.edu        → PROFESOR     (Roberto Garcia)  — facturador=True
  tutor@utn.edu           → TUTOR        (Fernando Diaz)
  nexo@utn.edu            → NEXO         (Ana Rodriguez)
  profesorPablo@utn.edu   → PROFESOR     (Pablo Sanchez) — asignado a PA/2026-S1 (seed 023), facturador=True
  alumno@utn.edu          → ALUMNO       (Alumno Test)

Usuarios alumno adicionales (creados por seed 023, contraseña Admin1234!):
  lucia.fernandez@alumnos.utn.edu   → ALUMNO
  nicolas.romero@alumnos.utn.edu    → ALUMNO
  valentina.cruz@alumnos.utn.edu    → ALUMNO
  santiago.ruiz@alumnos.utn.edu     → ALUMNO
  camila.diaz@alumnos.utn.edu       → ALUMNO

IDEMPOTENTE: usa ON CONFLICT DO NOTHING en todos los inserts.
Funciona con cualquier ENCRYPTION_KEY del entorno — cifra en runtime.

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-06-13
"""
from __future__ import annotations

import os
import sys
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEED_PASSWORD = "Admin1234!"

SEED_USERS = [
    # (email,                    nombre,     apellidos,   rol_nombre,    facturador)
    ("admin@utn.edu",            "Admin",    "Sistema",   "ADMIN",       False),
    ("coordinador@utn.edu",      "Carlos",   "Martinez",  "COORDINADOR", False),
    ("finanzas@utn.edu",         "Luis",     "Perez",     "FINANZAS",    False),
    ("profesor@utn.edu",         "Roberto",  "Garcia",    "PROFESOR",    True),
    ("tutor@utn.edu",            "Fernando", "Diaz",      "TUTOR",       False),
    ("nexo@utn.edu",             "Ana",      "Rodriguez", "NEXO",        False),
    ("profesorPablo@utn.edu",    "Pablo",    "Sanchez",   "PROFESOR",    True),
    ("alumno@utn.edu",           "Alumno",   "Test",      "ALUMNO",      False),
]


def upgrade() -> None:
    # Importar aquí para que la clave del entorno ya esté disponible
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from app.core.security import (
        encrypt_pii,
        hash_password,
        compute_email_lookup_hash,
    )

    enc_key = os.environ["ENCRYPTION_KEY"]
    password_hash = hash_password(SEED_PASSWORD)

    conn = op.get_bind()

    # Obtener el primer tenant activo (seed solo aplica a ambientes de dev)
    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()

    if tenant_row is None:
        # Si no hay tenant, no hay nada que seedear
        return

    tenant_id = tenant_row[0]

    for email, nombre, apellidos, rol_nombre, facturador in SEED_USERS:
        email_enc = encrypt_pii(email, enc_key)
        lookup_hash = compute_email_lookup_hash(email)
        user_id = uuid.uuid4()

        # Insertar usuario (idempotente por email_lookup_hash)
        conn.execute(sa.text("""
            INSERT INTO usuarios (
                id, tenant_id, email, email_lookup_hash, password_hash,
                nombre, apellidos, estado, facturador,
                created_at, updated_at
            )
            VALUES (
                :id, :tenant_id, :email, :lookup_hash, :password_hash,
                :nombre, :apellidos, 'activo', :facturador,
                now(), now()
            )
            ON CONFLICT (email_lookup_hash) DO NOTHING
        """), {
            "id": str(user_id),
            "tenant_id": str(tenant_id),
            "email": email_enc,
            "lookup_hash": lookup_hash,
            "password_hash": password_hash,
            "nombre": nombre,
            "apellidos": apellidos,
            "facturador": facturador,
        })

        # Recuperar el id real (puede ser el existente si hubo conflicto)
        row = conn.execute(
            sa.text("SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL"),
            {"h": lookup_hash},
        ).fetchone()
        if row is None:
            continue
        real_user_id = row[0]

        # Obtener el rol
        rol_row = conn.execute(
            sa.text("SELECT id FROM roles WHERE nombre = :n AND tenant_id = :t AND deleted_at IS NULL"),
            {"n": rol_nombre, "t": str(tenant_id)},
        ).fetchone()
        if rol_row is None:
            continue
        rol_id = rol_row[0]

        # Insertar asignación rol → usuario (idempotente)
        conn.execute(sa.text("""
            INSERT INTO asignaciones (
                id, tenant_id, usuario_id, rol_id,
                desde, hasta, materia_id, carrera_id, cohorte_id,
                comisiones, responsable_id,
                created_at, updated_at
            )
            VALUES (
                gen_random_uuid(), :tenant_id, :usuario_id, :rol_id,
                now(), NULL, NULL, NULL, NULL,
                '{}', NULL,
                now(), now()
            )
            ON CONFLICT DO NOTHING
        """), {
            "tenant_id": str(tenant_id),
            "usuario_id": str(real_user_id),
            "rol_id": str(rol_id),
        })


def downgrade() -> None:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from app.core.security import compute_email_lookup_hash

    conn = op.get_bind()
    emails = [u[0] for u in SEED_USERS]
    for email in emails:
        lookup_hash = compute_email_lookup_hash(email)
        conn.execute(sa.text("""
            UPDATE usuarios SET deleted_at = now()
            WHERE email_lookup_hash = :h
        """), {"h": lookup_hash})
