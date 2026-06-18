"""026 — Seed de aviso institucional para testing.

Inserta un aviso global (alcance=Global, severidad=Info, requiere_ack=True)
para que el alumno de prueba lo vea en su panel "Mis Avisos".

Contenido:
  - 1 aviso: "Bienvenidos al sistema de trazabilidad académica"
    - alcance: Global (visible a todos los usuarios autenticados del tenant)
    - severidad: Info
    - requiere_ack: True (el alumno debe confirmar lectura)
    - sin fecha de fin (vigente indefinidamente)

Revises: d5e6f7a8b9c0
Create Date: 2026-06-17
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e6f7a8b9c0d1"
down_revision: Union[str, None] = "d5e6f7a8b9c0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_AVISO_TITULO = "Bienvenidos al sistema de trazabilidad académica"


def _get(conn, sql: str, params: dict):
    return conn.execute(sa.text(sql), params).fetchone()


def _run(conn, sql: str, params: dict) -> None:
    conn.execute(sa.text(sql), params)


def upgrade() -> None:
    conn = op.get_bind()

    row = _get(conn, "SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1", {})
    if row is None:
        return
    tenant_id = str(row[0])

    ahora = datetime.now(timezone.utc)
    aviso_id = str(uuid.uuid4())

    _run(
        conn,
        """
        INSERT INTO aviso (
            id, tenant_id, titulo, cuerpo, alcance, severidad,
            requiere_ack, orden, inicio_en, fin_en, activo,
            created_at, updated_at, deleted_at
        ) VALUES (
            :id, :tenant_id, :titulo, :cuerpo, :alcance, :severidad,
            :requiere_ack, :orden, :inicio_en, NULL, TRUE,
            :now, :now, NULL
        )
        ON CONFLICT (id) DO NOTHING
        """,
        {
            "id": aviso_id,
            "tenant_id": tenant_id,
            "titulo": _AVISO_TITULO,
            "cuerpo": (
                "Esta plataforma centraliza tu seguimiento académico: podés ver tus calificaciones, "
                "reservar instancias de coloquio y recibir avisos institucionales. "
                "Si tenés dudas, contactá a tu coordinador de carrera."
            ),
            "alcance": "Global",
            "severidad": "Info",
            "requiere_ack": True,
            "orden": 0,
            "inicio_en": ahora,
            "now": ahora,
        },
    )


def downgrade() -> None:
    conn = op.get_bind()
    _run(conn, "DELETE FROM aviso WHERE titulo = :titulo", {"titulo": _AVISO_TITULO})
