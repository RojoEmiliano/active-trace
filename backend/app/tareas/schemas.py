"""
app/tareas/schemas.py — Pydantic schemas para el módulo de tareas internas (C-16).

Schemas:
  TareaCreate          — request para crear una tarea
  TareaResponse        — response con todos los campos públicos
  TareaAsignarRequest  — request para delegar una tarea
  TareaEstadoRequest   — request para cambiar el estado
  ComentarioCreate     — request para agregar un comentario
  ComentarioResponse   — response de un comentario
  TareaListResponse    — respuesta paginada de tareas
  ComentarioListResponse — respuesta paginada de comentarios

Reglas:
  - extra='forbid' en todos los schemas (RN del proyecto)
  - UUID internos — nunca legajos ni emails como identifiers
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.tareas.models import EstadoTarea


# ---------------------------------------------------------------------------
# Schemas de escritura
# ---------------------------------------------------------------------------

class TareaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(..., min_length=1, max_length=500, description="Título de la tarea")
    descripcion: str | None = Field(default=None, description="Descripción detallada (opcional)")
    asignado_a: uuid.UUID = Field(..., description="UUID del usuario destinatario")
    materia_id: uuid.UUID | None = Field(default=None, description="UUID de la materia (null = institucional)")
    contexto_id: uuid.UUID | None = Field(default=None, description="Referencia opaca a otra entidad")


class TareaAsignarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asignado_a: uuid.UUID = Field(..., description="UUID del nuevo usuario asignado")


class TareaEstadoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: EstadoTarea = Field(..., description="Nuevo estado de la tarea")


class ComentarioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texto: str = Field(..., min_length=1, description="Texto del comentario (no vacío)")


# ---------------------------------------------------------------------------
# Schemas de respuesta
# ---------------------------------------------------------------------------

class TareaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    titulo: str
    descripcion: str | None
    asignado_a: uuid.UUID
    asignado_por: uuid.UUID
    estado: EstadoTarea
    materia_id: uuid.UUID | None
    contexto_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class ComentarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    tarea_id: uuid.UUID
    autor_id: uuid.UUID
    texto: str
    creado_at: datetime


# ---------------------------------------------------------------------------
# Schemas de paginación / listado
# ---------------------------------------------------------------------------

class TareaListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[TareaResponse]
    total: int
    page: int
    page_size: int


class ComentarioListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ComentarioResponse]
    total: int
