"""
app/schemas/cohorte.py — DTOs de request/response para el módulo Cohorte (C-06).

Todos los schemas usan extra='forbid' (regla dura #5).
Los schemas de lectura usan from_attributes=True para validación desde ORM.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.cohorte import CohorteEstado


class CohorteCreate(BaseModel):
    """Payload para crear una nueva Cohorte."""

    model_config = ConfigDict(extra="forbid")

    carrera_id: uuid.UUID = Field(
        ...,
        description="UUID de la Carrera a la que pertenece esta cohorte (debe ser Activa)",
    )
    nombre: str = Field(
        ...,
        max_length=100,
        description="Nombre identificador de la cohorte (ej.: MAR-2026)",
    )
    anio: int = Field(
        ...,
        description="Año académico de la cohorte",
    )
    vig_desde: date = Field(
        ...,
        description="Inicio de vigencia de la cohorte",
    )
    vig_hasta: date | None = Field(
        default=None,
        description="Fin de vigencia (omitir para vigencia abierta)",
    )


class CohorteUpdate(BaseModel):
    """Payload para actualizar parcialmente una Cohorte (PATCH).

    Todos los campos son opcionales — solo los provistos se actualizan.
    No se puede cambiar carrera_id después de la creación.
    """

    model_config = ConfigDict(extra="forbid")

    nombre: str | None = Field(
        default=None,
        max_length=100,
        description="Nuevo nombre de la cohorte",
    )
    anio: int | None = Field(
        default=None,
        description="Nuevo año académico",
    )
    vig_desde: date | None = Field(
        default=None,
        description="Nueva fecha de inicio de vigencia",
    )
    vig_hasta: date | None = Field(
        default=None,
        description="Nueva fecha de fin de vigencia",
    )
    estado: CohorteEstado | None = Field(
        default=None,
        description="Nuevo estado: Activa o Inactiva",
    )


class CohorteRead(BaseModel):
    """Response DTO — representación completa de una Cohorte."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    carrera_id: uuid.UUID
    nombre: str
    anio: int
    vig_desde: date
    vig_hasta: date | None
    estado: CohorteEstado
    created_at: datetime
    updated_at: datetime
