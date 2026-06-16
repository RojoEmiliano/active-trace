"""
app/models/materia.py — Modelo ORM para la entidad Materia (C-06).

Materia representa una asignatura del catálogo académico del tenant.
Hereda UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin.

Tabla: materia
Unicidad: (tenant_id, codigo) — el código de materia es único dentro del tenant.

Regla de dominio: el catálogo de materias es propio de cada tenant.
La vinculación Materia ↔ Carrera se realiza vía Asignación (C-07).
"""
from __future__ import annotations

import enum

from sqlalchemy import Enum, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class MateriaEstado(str, enum.Enum):
    """Estado de ciclo de vida de una Materia.

    - activa: la materia está vigente y puede ser asignada a cohortes.
    - inactiva: la materia está fuera de uso pero sus datos históricos permanecen.
    """

    activa = "Activa"
    inactiva = "Inactiva"


class Materia(
    Base,
    UUIDPrimaryKeyMixin,
    TenantMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Asignatura del catálogo académico del tenant.

    El catálogo de materias es único por tenant. El `codigo` identifica
    la materia de forma corta (ej.: "PROG_I") y es la clave de negocio
    para integración con Moodle y otros módulos.

    La vinculación de una Materia a una Carrera/Cohorte específica se
    realiza mediante la entidad Asignación (C-07), no en este modelo.

    Restricciones:
      - (tenant_id, codigo) UNIQUE: el código es único dentro del tenant.
      - estado: Activa (default) o Inactiva.
      - soft delete: deleted_at (nunca hard delete).
    """

    __tablename__ = "materia"
    __table_args__ = (
        UniqueConstraint("tenant_id", "codigo", name="uq_materia_tenant_codigo"),
        {"comment": "Catálogo de asignaturas del tenant"},
    )

    codigo: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Código único de la materia dentro del tenant (ej.: PROG_I)",
    )
    nombre: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Nombre completo de la materia",
    )
    categoria: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Categoría de la materia para cálculo de plus salarial (RN-33). "
                "Libre texto; el tenant es responsable de alinear con salario_plus.grupo.",
    )
    estado: Mapped[MateriaEstado] = mapped_column(
        Enum(
            MateriaEstado,
            name="materia_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=MateriaEstado.activa,
        server_default="Activa",
        comment="Estado de negocio: Activa o Inactiva",
    )

    def __init__(self, **kwargs):
        """Asegurar defaults Python en la construcción del objeto."""
        kwargs.setdefault("estado", MateriaEstado.activa)
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<Materia id={self.id} codigo={self.codigo!r} estado={self.estado}>"
