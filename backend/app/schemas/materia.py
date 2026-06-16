"""
app/schemas/materia.py — DTOs de request/response para el módulo Materia (C-06).

Todos los schemas usan extra='forbid' (regla dura #5).
Los schemas de lectura usan from_attributes=True para validación desde ORM.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.materia import MateriaEstado


class MateriaCreate(BaseModel):
    """Payload para crear una nueva Materia."""

    model_config = ConfigDict(extra="forbid")

    codigo: str = Field(
        ...,
        max_length=50,
        description="Código único de la materia dentro del tenant (ej.: PROG_I)",
    )
    nombre: str = Field(
        ...,
        max_length=500,
        description="Nombre completo de la materia",
    )
    categoria: str | None = Field(
        default=None,
        max_length=50,
        description="Categoría para cálculo de plus salarial (RN-33). Opcional.",
    )


class MateriaUpdate(BaseModel):
    """Payload para actualizar parcialmente una Materia (PATCH).

    Todos los campos son opcionales — solo los provistos se actualizan.
    """

    model_config = ConfigDict(extra="forbid")

    codigo: str | None = Field(
        default=None,
        max_length=50,
        description="Nuevo código de la materia",
    )
    nombre: str | None = Field(
        default=None,
        max_length=500,
        description="Nuevo nombre de la materia",
    )
    categoria: str | None = Field(
        default=None,
        max_length=50,
        description="Nueva categoría de la materia",
    )
    estado: MateriaEstado | None = Field(
        default=None,
        description="Nuevo estado: Activa o Inactiva",
    )


class MateriaRead(BaseModel):
    """Response DTO — representación completa de una Materia."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    codigo: str
    nombre: str
    categoria: str | None
    estado: MateriaEstado
    created_at: datetime
    updated_at: datetime
