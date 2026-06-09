"""
app/models/carrera.py — Modelo ORM para la entidad Carrera (C-06).

Carrera representa un programa académico de un tenant.
Hereda UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin.

Tabla: carrera
Unicidad: (tenant_id, codigo) — un código de carrera es único dentro del tenant.
Estado de negocio: Activa/Inactiva (campo estado, independiente de soft delete).

Regla de dominio: una carrera inactiva no admite nuevas cohortes.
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


class CarreraEstado(str, enum.Enum):
    """Estado de ciclo de vida de una Carrera.

    - activa: la carrera acepta nuevas cohortes e inscripciones.
    - inactiva: la carrera está desactivada; no se pueden crear nuevas cohortes.
      Los datos históricos (cohortes, inscripciones) permanecen intactos.
    """

    activa = "Activa"
    inactiva = "Inactiva"


class Carrera(
    Base,
    UUIDPrimaryKeyMixin,
    TenantMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Programa académico de un tenant.

    Una carrera agrupa cohortes y define la estructura curricular del tenant.
    El campo `codigo` es el identificador de negocio (ej.: "TUPAD"); el `id`
    UUID es el identificador técnico de las FKs.

    Restricciones:
      - (tenant_id, codigo) UNIQUE: el código es único dentro del tenant.
      - estado: Activa (default) o Inactiva. Solo las carreras Activas admiten
        nuevas cohortes.
      - soft delete: deleted_at (nunca hard delete).
    """

    __tablename__ = "carrera"
    __table_args__ = (
        UniqueConstraint("tenant_id", "codigo", name="uq_carrera_tenant_codigo"),
        {"comment": "Programa académico del tenant — catálogo de carreras"},
    )

    codigo: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Código único de la carrera dentro del tenant (ej.: TUPAD)",
    )
    nombre: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Nombre completo de la carrera",
    )
    estado: Mapped[CarreraEstado] = mapped_column(
        Enum(
            CarreraEstado,
            name="carrera_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=CarreraEstado.activa,
        server_default="Activa",
        comment="Estado de negocio: Activa (acepta cohortes) o Inactiva",
    )

    def __init__(self, **kwargs):
        """Asegurar defaults Python en la construcción del objeto."""
        kwargs.setdefault("estado", CarreraEstado.activa)
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<Carrera id={self.id} codigo={self.codigo!r} estado={self.estado}>"
