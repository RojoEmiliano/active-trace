"""024 — Fix facturador en usuarios seed de PROFESOR.

Marca como facturador=True a los usuarios PROFESOR del seed de dev
(Roberto Garcia y Pablo Sanchez) para que aparezcan en el select
de Facturas en el módulo de Finanzas.

IDEMPOTENTE: usa UPDATE con WHERE — no falla si ya están en True.

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-06-17
"""
from __future__ import annotations

import os
import sys
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, None] = "b1c2d3e4f5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PROFESORES_FACTURADORES = [
    "profesor@utn.edu",
    "profesorPablo@utn.edu",
]


def upgrade() -> None:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from app.core.security import compute_email_lookup_hash

    conn = op.get_bind()
    for email in PROFESORES_FACTURADORES:
        lookup_hash = compute_email_lookup_hash(email)
        conn.execute(sa.text("""
            UPDATE usuarios
            SET facturador = TRUE, updated_at = now()
            WHERE email_lookup_hash = :h AND deleted_at IS NULL
        """), {"h": lookup_hash})


def downgrade() -> None:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from app.core.security import compute_email_lookup_hash

    conn = op.get_bind()
    for email in PROFESORES_FACTURADORES:
        lookup_hash = compute_email_lookup_hash(email)
        conn.execute(sa.text("""
            UPDATE usuarios
            SET facturador = FALSE, updated_at = now()
            WHERE email_lookup_hash = :h AND deleted_at IS NULL
        """), {"h": lookup_hash})
