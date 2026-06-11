"""014_fix_usuario_estado_lowercase — Normaliza valores del ENUM usuario_estado a minúsculas.

Renombra 'Activo' → 'activo' e 'Inactivo' → 'inactivo' en el tipo PostgreSQL.
El almacenamiento interno de PG usa OIDs para los valores de ENUM, por lo que
el rename es instantáneo y no requiere reescribir filas existentes.
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "d0e1f2a3b4c5"
down_revision: Union[str, None] = "c1d2e3f4a5b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE usuario_estado RENAME VALUE 'Activo' TO 'activo'")
    op.execute("ALTER TYPE usuario_estado RENAME VALUE 'Inactivo' TO 'inactivo'")
    op.execute("ALTER TABLE usuarios ALTER COLUMN estado SET DEFAULT 'activo'")


def downgrade() -> None:
    op.execute("ALTER TABLE usuarios ALTER COLUMN estado SET DEFAULT 'Activo'")
    op.execute("ALTER TYPE usuario_estado RENAME VALUE 'activo' TO 'Activo'")
    op.execute("ALTER TYPE usuario_estado RENAME VALUE 'inactivo' TO 'Inactivo'")
