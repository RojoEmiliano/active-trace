"""
app/models/calificacion.py — Modelo Calificacion: nota de un alumno en una actividad (C-10).

Calificacion vincula a un alumno (EntradaPadron) con una actividad evaluable.
El campo `aprobado` es DERIVADO: se calcula al importar comparando la nota contra
UmbralMateria. No se recalcula automáticamente si el umbral cambia.

Tabla: calificacion
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class OrigenCalificacion(str, enum.Enum):
    importado = "Importado"
    manual = "Manual"


class Calificacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Nota de un alumno en una actividad evaluable.

    El campo `aprobado` se calcula en el service al momento de la importación
    y se persiste — no se recalcula en queries analíticos.
    """

    __tablename__ = "calificacion"
    __table_args__ = (
        Index("ix_calificacion_tenant_mat_asig", "tenant_id", "materia_id", "asignacion_id"),
        Index("ix_calificacion_entrada_padron", "entrada_padron_id"),
        {"comment": "Calificaciones de alumnos por actividad, con aprobado derivado"},
    )

    entrada_padron_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("entrada_padron.id"),
        nullable=True,
        default=None,
        comment="FK a EntradaPadron (NULL si el email del LMS no está en el padrón)",
    )
    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK a la Materia asociada",
    )
    asignacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asignaciones.id"),
        nullable=False,
        comment="FK a la Asignacion del docente — scope del umbral",
    )
    actividad: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
        comment="Nombre de la actividad evaluable (columna del archivo LMS)",
    )
    nota_numerica: Mapped[float | None] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        default=None,
        comment="Nota numérica (NULL si la nota es textual)",
    )
    nota_textual: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        default=None,
        comment="Nota textual (NULL si la nota es numérica)",
    )
    aprobado: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        comment="Derivado: nota_numerica >= umbral OR nota_textual IN valores_aprobatorios",
    )
    origen: Mapped[OrigenCalificacion] = mapped_column(
        Enum(OrigenCalificacion, name="origen_calificacion", create_type=False,
             values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=OrigenCalificacion.importado,
        comment="Importado desde LMS o ingresado manualmente",
    )
    importado_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Timestamp de la importación (NULL si origen=Manual)",
    )
