"""034 — materia: normalizar MateriaEstado a minúsculas.

El enum tenía "Activa"/"Inactiva" (mayúscula) pero el resto del sistema
usa minúsculas. El frontend enviaba "activa"/"inactiva" → 422.

Revision ID: g4h5i6j7k8l9
Revises: f3g4h5i6j7k8
Create Date: 2026-06-18
"""
from __future__ import annotations

from typing import Union

from alembic import op

revision: str = "g4h5i6j7k8l9"
down_revision: Union[str, None] = "f3g4h5i6j7k8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Soltar el default antes de alterar el tipo
    op.execute("ALTER TABLE materia ALTER COLUMN estado DROP DEFAULT")
    # 2. Convertir la columna a texto para poder cambiar el tipo de enum
    op.execute("ALTER TABLE materia ALTER COLUMN estado TYPE text")
    # 3. Normalizar los valores existentes a minúscula
    op.execute("UPDATE materia SET estado = 'activa' WHERE estado = 'Activa'")
    op.execute("UPDATE materia SET estado = 'inactiva' WHERE estado = 'Inactiva'")
    # 4. Recrear el tipo enum con valores en minúscula
    op.execute("DROP TYPE IF EXISTS materia_estado")
    op.execute("CREATE TYPE materia_estado AS ENUM ('activa', 'inactiva')")
    # 5. Volver a tipar la columna con el nuevo enum
    op.execute(
        "ALTER TABLE materia ALTER COLUMN estado "
        "TYPE materia_estado USING estado::materia_estado"
    )
    # 6. Restaurar el default en minúscula
    op.execute("ALTER TABLE materia ALTER COLUMN estado SET DEFAULT 'activa'")


def downgrade() -> None:
    op.execute("ALTER TABLE materia ALTER COLUMN estado DROP DEFAULT")
    op.execute("ALTER TABLE materia ALTER COLUMN estado TYPE text")
    op.execute("UPDATE materia SET estado = 'Activa' WHERE estado = 'activa'")
    op.execute("UPDATE materia SET estado = 'Inactiva' WHERE estado = 'inactiva'")
    op.execute("DROP TYPE IF EXISTS materia_estado")
    op.execute("CREATE TYPE materia_estado AS ENUM ('Activa', 'Inactiva')")
    op.execute(
        "ALTER TABLE materia ALTER COLUMN estado "
        "TYPE materia_estado USING estado::materia_estado"
    )
    op.execute("ALTER TABLE materia ALTER COLUMN estado SET DEFAULT 'Activa'")
