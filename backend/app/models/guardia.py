"""
app/models/guardia.py — Modelo Guardia: registro de guardia de atención (C-13).

El TUTOR registra sus guardias de atención; COORDINADOR/ADMIN pueden consultarlas.

Tabla: guardia
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Guardia(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Registro de guardia de atención.

    Asociada al tutor (via asignacion_id) y al contexto académico
    (materia, carrera, cohorte). Inmutable una vez creada (no hay edición).
    """

    __tablename__ = "guardia"
    __table_args__ = (
        Index("ix_guardia_tenant_asignacion", "tenant_id", "asignacion_id"),
        Index("ix_guardia_tenant_fecha", "tenant_id", "fecha_hora"),
        {"comment": "Registro de guardia de atención de un tutor"},
    )

    asignacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asignaciones.id"),
        nullable=False,
        comment="FK → Asignacion del tutor que registra la guardia",
    )
    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK → Materia en contexto de la guardia",
    )
    carrera_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("carrera.id"),
        nullable=True,
        default=None,
        comment="FK → Carrera (opcional)",
    )
    cohorte_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=True,
        default=None,
        comment="FK → Cohorte (opcional)",
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha y hora de la guardia",
    )
    duracion_minutos: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Duración de la guardia en minutos",
    )
    notas: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="Notas adicionales del tutor sobre la guardia",
    )

    def __repr__(self) -> str:
        return (
            f"<Guardia id={self.id} asignacion_id={self.asignacion_id} "
            f"fecha_hora={self.fecha_hora}>"
        )
