"""
app/schemas/fechas_academicas.py — DTOs de request/response para FechaAcademica (C-17).

Todos los schemas usan extra='forbid' (regla dura #5).
Los schemas de lectura usan from_attributes=True para validación desde ORM.

D3: periodo es informativo — no forma parte de la clave de unicidad.
D4: FragmentoLmsResponse contiene solo el campo 'fragmento' (markdown).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.fecha_academica import TipoFechaAcademica


class FechaAcademicaCreate(BaseModel):
    """Payload para crear una nueva fecha académica."""

    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID = Field(
        ...,
        description="UUID de la Materia de la fecha evaluativa",
    )
    cohorte_id: uuid.UUID = Field(
        ...,
        description="UUID de la Cohorte de la fecha evaluativa",
    )
    tipo: TipoFechaAcademica = Field(
        ...,
        description="Tipo de instancia evaluativa: Parcial, TP, Coloquio, Recuperatorio",
    )
    numero: int = Field(
        ...,
        ge=1,
        description="Número de instancia (ej: 1 = 1er Parcial, 2 = 2do Parcial)",
    )
    fecha: date = Field(
        ...,
        description="Fecha del examen o evaluación",
    )
    titulo: str = Field(
        ...,
        max_length=500,
        description="Denominación descriptiva de la instancia evaluativa",
    )
    descripcion: str | None = Field(
        default=None,
        description="Descripción adicional opcional",
    )
    periodo: str | None = Field(
        default=None,
        max_length=100,
        description="Período informativo (ej: '2026-1') — no es parte de la clave de unicidad",
    )


class FechaAcademicaUpdate(BaseModel):
    """Payload para actualizar parcialmente una fecha académica (PATCH).

    Solo se actualizan los campos provistos (no-None).
    Los campos que identifican la instancia (tipo, numero, materia_id, cohorte_id)
    NO son editables — requieren eliminar y recrear.
    """

    model_config = ConfigDict(extra="forbid")

    fecha: date | None = Field(
        default=None,
        description="Nueva fecha del examen",
    )
    titulo: str | None = Field(
        default=None,
        max_length=500,
        description="Nueva denominación descriptiva",
    )
    descripcion: str | None = Field(
        default=None,
        description="Nueva descripción adicional",
    )
    periodo: str | None = Field(
        default=None,
        max_length=100,
        description="Nuevo período informativo",
    )


class FechaAcademicaResponse(BaseModel):
    """Response DTO — representación completa de una FechaAcademica activa."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    materia_id: uuid.UUID
    cohorte_id: uuid.UUID
    tipo: TipoFechaAcademica
    numero: int
    fecha: date
    titulo: str
    descripcion: str | None
    periodo: str | None
    created_at: datetime
    updated_at: datetime


class FragmentoLmsResponse(BaseModel):
    """Response DTO — fragmento markdown generado para publicar en el LMS.

    D4: el fragmento es texto plano/markdown. El endpoint es de solo lectura.
    """

    model_config = ConfigDict(extra="forbid")

    fragmento: str = Field(
        ...,
        description="Texto markdown con las fechas evaluativas listo para publicar en el LMS",
    )
