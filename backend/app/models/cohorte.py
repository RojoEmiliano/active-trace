"""
app/models/cohorte.py — Modelo ORM para la entidad Cohorte (C-06).

Cohorte representa una camada de estudiantes dentro de una Carrera.
Hereda UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin.

Tabla: cohorte
FK obligatoria: carrera_id -> carrera.id
Unicidad: (tenant_id, carrera_id, nombre)

Regla de dominio: solo se pueden crear cohortes en carreras con estado=Activa.
"""
from __future__ import annotations

import enum
import uuid
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class CohorteEstado(str, enum.Enum):
    """Estado de ciclo de vida de una Cohorte.

    - activa: la cohorte está en vigencia; admite nuevas inscripciones.
    - inactiva: la cohorte está cerrada; no acepta nuevos alumnos.
    """

    activa = "Activa"
    inactiva = "Inactiva"


class Cohorte(
    Base,
    UUIDPrimaryKeyMixin,
    TenantMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Camada de estudiantes de una Carrera.

    Una cohorte identifica un grupo de alumnos que cursan juntos una misma
    carrera, agrupados por año y período de inicio.

    Ejemplo: "MAR-2026" — camada que inicia en marzo de 2026.

    Restricciones:
      - carrera_id: FK obligatoria a carrera.id. Solo carreras Activas aceptan
        nuevas cohortes.
      - (tenant_id, carrera_id, nombre) UNIQUE: el nombre de la cohorte es
        único dentro de la carrera en el tenant.
      - vig_hasta: nullable — vigencia abierta mientras el campo sea NULL.
    """

    __tablename__ = "cohorte"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "carrera_id", "nombre",
            name="uq_cohorte_tenant_carrera_nombre",
        ),
        {"comment": "Camada de estudiantes de una Carrera"},
    )

    carrera_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("carrera.id"),
        nullable=False,
        index=True,
        comment="FK a la Carrera a la que pertenece esta cohorte",
    )
    nombre: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Nombre identificador de la cohorte (ej.: MAR-2026)",
    )
    anio: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Año académico de la cohorte",
    )
    vig_desde: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Inicio de vigencia de la cohorte",
    )
    vig_hasta: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fin de vigencia (NULL = vigencia abierta)",
    )
    estado: Mapped[CohorteEstado] = mapped_column(
        Enum(
            CohorteEstado,
            name="cohorte_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=CohorteEstado.activa,
        server_default="Activa",
        comment="Estado de negocio: Activa o Inactiva",
    )

    # Relationship (lazy load — solo para uso explícito, no cargado por defecto)
    carrera: Mapped["Carrera"] = relationship(  # type: ignore[name-defined]
        "Carrera",
        foreign_keys=[carrera_id],
        lazy="select",
    )

    def __init__(self, **kwargs):
        """Asegurar defaults Python en la construcción del objeto."""
        kwargs.setdefault("estado", CohorteEstado.activa)
        kwargs.setdefault("vig_hasta", None)
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return (
            f"<Cohorte id={self.id} nombre={self.nombre!r} "
            f"carrera_id={self.carrera_id} estado={self.estado}>"
        )
