"""
app/schemas/carrera.py — DTOs de request/response para el módulo Carrera (C-06).

Todos los schemas usan extra='forbid' (regla dura #5).
Los schemas de lectura usan from_attributes=True para validación desde ORM.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.carrera import CarreraEstado


class CarreraCreate(BaseModel):
    """Payload para crear una nueva Carrera."""

    model_config = ConfigDict(extra="forbid")

    codigo: str = Field(
        ...,
        max_length=50,
        description="Código único de la carrera dentro del tenant (ej.: TUPAD)",
    )
    nombre: str = Field(
        ...,
        max_length=500,
        description="Nombre completo de la carrera",
    )


class CarreraUpdate(BaseModel):
    """Payload para actualizar parcialmente una Carrera (PATCH).

    Todos los campos son opcionales — solo los provistos se actualizan.
    """

    model_config = ConfigDict(extra="forbid")

    codigo: str | None = Field(
        default=None,
        max_length=50,
        description="Nuevo código de la carrera",
    )
    nombre: str | None = Field(
        default=None,
        max_length=500,
        description="Nuevo nombre de la carrera",
    )
    estado: CarreraEstado | None = Field(
        default=None,
        description="Nuevo estado de negocio: Activa o Inactiva",
    )


class CarreraRead(BaseModel):
    """Response DTO — representación completa de una Carrera."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    codigo: str
    nombre: str
    estado: CarreraEstado
    created_at: datetime
    updated_at: datetime
