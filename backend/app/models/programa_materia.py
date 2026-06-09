"""
app/models/programa_materia.py — Modelo ProgramaMateria (C-17).

ProgramaMateria: asocia un documento de programa oficial a una combinación
materia × carrera × cohorte dentro de un tenant.

Tabla: programa_materia
Multi-tenancy: tenant_id en todas las entidades.
Soft delete: deleted_at (null = activo, non-null = eliminado lógicamente).

Unicidad: un único registro activo por (tenant_id, materia_id, carrera_id, cohorte_id).
El índice UNIQUE condicional se define en __table_args__ con WHERE deleted_at IS NULL.

D1: referencia_archivo es texto opaco (URL / object key). El backend no valida ni
    accede al contenido del archivo.
D2: el upsert lógico (soft delete del anterior + nuevo registro) se implementa
    en el repositorio/servicio.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class ProgramaMateria(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Programa oficial de una materia para una combinación carrera × cohorte.

    Un único registro activo por (tenant_id, materia_id, carrera_id, cohorte_id).
    Subir un nuevo programa para la misma combinación hace soft delete del anterior
    (upsert lógico — decisión D2).

    Campos:
      materia_id        : FK → materia.id
      carrera_id        : FK → carrera.id
      cohorte_id        : FK → cohorte.id
      titulo            : Nombre descriptivo del documento
      referencia_archivo: Texto opaco — URL pre-firmada, object key, etc.
      cargado_por       : FK → usuarios.id (usuario que realizó la carga)
      cargado_at        : Timestamp de la carga (auditoría básica)
    """

    __tablename__ = "programa_materia"
    __table_args__ = (
        Index("ix_programa_materia_tenant_materia", "tenant_id", "materia_id"),
        Index("ix_programa_materia_tenant_cohorte", "tenant_id", "cohorte_id"),
        # Índice UNIQUE condicional D3: un solo programa activo por combinación.
        # La condición WHERE deleted_at IS NULL garantiza que versiones anteriores
        # (soft-deleted) no violen la restricción.
        Index(
            "uq_programa_materia_activo",
            "tenant_id", "materia_id", "carrera_id", "cohorte_id",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        {"comment": "Programa oficial de materia por combinación carrera × cohorte"},
    )

    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK a la Materia del programa",
    )
    carrera_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("carrera.id"),
        nullable=False,
        comment="FK a la Carrera del programa",
    )
    cohorte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=False,
        comment="FK a la Cohorte del programa",
    )
    titulo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Nombre descriptivo del documento de programa",
    )
    referencia_archivo: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Referencia opaca al archivo (URL pre-firmada, object key, etc.)",
    )
    cargado_por: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al Usuario que realizó la carga",
    )
    cargado_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timestamp de la carga del programa",
    )

    def __repr__(self) -> str:
        return (
            f"<ProgramaMateria id={self.id} materia_id={self.materia_id} "
            f"cohorte_id={self.cohorte_id} titulo={self.titulo!r}>"
        )
