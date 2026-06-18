"""027 — Seed de grilla salarial para testing del módulo de finanzas.

Inserta SalarioBase y SalarioPlus con valores realistas para que el usuario
FINANZAS (Luis) pueda testear el flujo completo:

  Grilla salarial cargada → Calcular → Liquidaciones con totales reales → Cerrar período

Valores Base (por rol):
  COORDINADOR  → $150.000 / mes
  PROFESOR     → $80.000  / mes
  TUTOR        → $60.000  / mes
  NEXO         → $120.000 / mes

Plus (grupo "Troncal" — categoría de las materias del seed):
  COORDINADOR + Troncal → $20.000 por comisión
  PROFESOR    + Troncal → $15.000 por comisión
  TUTOR       + Troncal → $10.000 por comisión
  NEXO        + Troncal → $18.000 por comisión

Con esto, el cálculo para 2026-S1 / 2026-06 produce:
  Carlos (COORDINADOR, relación de dependencia):
    Base: $150.000 + Plus Troncal × 1 comisión: $20.000 = Total: $170.000
  Pablo/Roberto (PROFESOR, facturadores):
    excluido_por_factura=True → aparecen en tabla pero NO suman al total general

IDEMPOTENTE: usa ON CONFLICT DO NOTHING.

Revision ID: f7a8b9c0d1e2
Revises:     e6f7a8b9c0d1
Create Date: 2026-06-18
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f7a8b9c0d1e2"
down_revision: Union[str, None] = "e6f7a8b9c0d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DESDE = date(2026, 1, 1)

SALARIOS_BASE = [
    # (rol,          monto)
    ("COORDINADOR",  150_000.00),
    ("PROFESOR",      80_000.00),
    ("TUTOR",         60_000.00),
    ("NEXO",         120_000.00),
]

SALARIOS_PLUS = [
    # (grupo,     rol,           monto,     descripcion)
    ("Troncal", "COORDINADOR",  20_000.00, "Plus por materia Troncal — Coordinador"),
    ("Troncal", "PROFESOR",     15_000.00, "Plus por materia Troncal — Profesor"),
    ("Troncal", "TUTOR",        10_000.00, "Plus por materia Troncal — Tutor"),
    ("Troncal", "NEXO",         18_000.00, "Plus por materia Troncal — Nexo"),
]


def upgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    for rol, monto in SALARIOS_BASE:
        conn.execute(sa.text("""
            INSERT INTO salario_base (id, tenant_id, rol, monto, desde, hasta, created_at, updated_at)
            VALUES (gen_random_uuid(), :tenant_id, :rol, :monto, :desde, NULL, now(), now())
            ON CONFLICT DO NOTHING
        """), {
            "tenant_id": tenant_id,
            "rol": rol,
            "monto": monto,
            "desde": _DESDE,
        })

    for grupo, rol, monto, descripcion in SALARIOS_PLUS:
        conn.execute(sa.text("""
            INSERT INTO salario_plus (id, tenant_id, grupo, rol, monto, descripcion, desde, hasta, created_at, updated_at)
            VALUES (gen_random_uuid(), :tenant_id, :grupo, :rol, :monto, :descripcion, :desde, NULL, now(), now())
            ON CONFLICT DO NOTHING
        """), {
            "tenant_id": tenant_id,
            "grupo": grupo,
            "rol": rol,
            "monto": monto,
            "descripcion": descripcion,
            "desde": _DESDE,
        })


def downgrade() -> None:
    conn = op.get_bind()

    tenant_row = conn.execute(
        sa.text("SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1")
    ).fetchone()
    if tenant_row is None:
        return

    tenant_id = str(tenant_row[0])

    conn.execute(sa.text(
        "UPDATE salario_base SET deleted_at = now() WHERE tenant_id = :t AND deleted_at IS NULL"
    ), {"t": tenant_id})

    conn.execute(sa.text(
        "UPDATE salario_plus SET deleted_at = now() WHERE tenant_id = :t AND deleted_at IS NULL"
    ), {"t": tenant_id})
