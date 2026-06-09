"""
app/schemas/programas.py — DTOs de request/response para ProgramaMateria (C-17).

Todos los schemas usan extra='forbid' (regla dura #5).
Los schemas de lectura usan from_attributes=True para validación desde ORM.

D1: referencia_archivo es texto opaco — el cliente provee la URL/key resuelta.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProgramaMateriaCreate(BaseModel):
    """Payload para crear o reemplazar un programa de materia."""

    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID = Field(
        ...,
        description="UUID de la Materia a la que pertenece el programa",
    )
    carrera_id: uuid.UUID = Field(
        ...,
        description="UUID de la Carrera a la que pertenece el programa",
    )
    cohorte_id: uuid.UUID = Field(
        ...,
        description="UUID de la Cohorte a la que pertenece el programa",
    )
    titulo: str = Field(
        ...,
        max_length=500,
        description="Nombre descriptivo del documento de programa",
    )
    referencia_archivo: str = Field(
        ...,
        min_length=1,
        description="Referencia opaca al archivo (URL pre-firmada, object key, etc.)",
    )


class ProgramaMateriaResponse(BaseModel):
    """Response DTO — representación completa de un ProgramaMateria activo."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    materia_id: uuid.UUID
    carrera_id: uuid.UUID
    cohorte_id: uuid.UUID
    titulo: str
    referencia_archivo: str
    cargado_por: uuid.UUID
    cargado_at: datetime
    created_at: datetime
    updated_at: datetime
