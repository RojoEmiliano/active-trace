"""
app/models/fecha_academica.py — Modelo FechaAcademica (C-17).

FechaAcademica: calendariza instancias evaluativas (Parcial, TP, Coloquio,
Recuperatorio) por materia × cohorte × tipo × número dentro de un tenant.

Tabla: fecha_academica
Multi-tenancy: tenant_id en todas las entidades.
Soft delete: deleted_at (null = activo, non-null = eliminado lógicamente).

Unicidad (D3): la combinación (tenant_id, materia_id, cohorte_id, tipo, numero)
identifica una instancia evaluativa de forma unívoca. El campo periodo es
informativo y no forma parte de la clave de unicidad.

NOTA: EvaluacionTipo ya existe en el módulo de coloquios (C-14). Para FechaAcademica
usamos el mismo enum de valores pero definimos TipoFechaAcademica localmente para
no crear dependencias directas entre módulos y evitar colisiones de nombre de tipo
SQL. Los valores del enum son idénticos.
"""
from __future__ import annotations

import enum
import uuid
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class TipoFechaAcademica(str, enum.Enum):
    """Tipo de instancia evaluativa en el calendario académico."""

    parcial = "Parcial"
    tp = "TP"
    coloquio = "Coloquio"
    recuperatorio = "Recuperatorio"


class FechaAcademica(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Fecha evaluativa en el calendario académico.

    Registra cuándo se realiza una instancia evaluativa específica
    (ej. 1er Parcial de Matemática, Cohorte 2025) para publicar en el LMS.

    La combinación (tenant_id, materia_id, cohorte_id, tipo, numero) es única
    entre registros activos (índice UNIQUE condicional sobre deleted_at IS NULL).

    Campos:
      materia_id  : FK → materia.id
      cohorte_id  : FK → cohorte.id
      tipo        : Parcial | TP | Coloquio | Recuperatorio
      numero      : Número de instancia (ej: 1 = 1er Parcial, 2 = 2do Parcial)
      fecha       : Fecha del examen / evaluación
      titulo      : Denominación descriptiva (ej: "Primer Parcial Presencial")
      descripcion : Descripción adicional opcional
      periodo     : Período informativo (ej: "2026-1") — no parte de la unicidad
    """

    __tablename__ = "fecha_academica"
    __table_args__ = (
        Index("ix_fecha_academica_tenant_materia", "tenant_id", "materia_id"),
        Index("ix_fecha_academica_tenant_cohorte", "tenant_id", "cohorte_id"),
        Index("ix_fecha_academica_tenant_fecha", "tenant_id", "fecha"),
        # Índice UNIQUE condicional D3: un solo registro activo por instancia evaluativa.
        Index(
            "uq_fecha_academica_activa",
            "tenant_id", "materia_id", "cohorte_id", "tipo", "numero",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        {"comment": "Fechas evaluativas del calendario académico por tenant"},
    )

    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK a la Materia de la fecha evaluativa",
    )
    cohorte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=False,
        comment="FK a la Cohorte de la fecha evaluativa",
    )
    tipo: Mapped[TipoFechaAcademica] = mapped_column(
        Enum(
            TipoFechaAcademica,
            name="tipo_fecha_academica",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        comment="Tipo de instancia evaluativa: Parcial, TP, Coloquio, Recuperatorio",
    )
    numero: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Número de instancia (ej: 1 = 1er Parcial, 2 = 2do Parcial)",
    )
    fecha: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Fecha del examen o evaluación",
    )
    titulo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Denominación descriptiva de la instancia evaluativa",
    )
    descripcion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="Descripción adicional opcional",
    )
    periodo: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        default=None,
        comment="Período informativo (ej: '2026-1') — no parte de la clave de unicidad",
    )

    def __repr__(self) -> str:
        return (
            f"<FechaAcademica id={self.id} materia_id={self.materia_id} "
            f"tipo={self.tipo} numero={self.numero} fecha={self.fecha}>"
        )
