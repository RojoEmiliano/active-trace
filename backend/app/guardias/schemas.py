"""
app/guardias/schemas.py — Pydantic schemas para guardias (C-13).

Task 3.1:
  - GuardiaCreate
  - GuardiaResponse
  - GuardiaListParams (filtros opcionales para consulta)
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GuardiaCreate(BaseModel):
    """Request schema para registrar una Guardia.

    asignacion_id se toma del usuario autenticado en el service — no del body.
    """

    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    fecha_hora: datetime
    duracion_minutos: int
    notas: str | None = None


class GuardiaResponse(BaseModel):
    """Response schema para una Guardia."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    asignacion_id: uuid.UUID
    materia_id: uuid.UUID
    carrera_id: uuid.UUID | None
    cohorte_id: uuid.UUID | None
    fecha_hora: datetime
    duracion_minutos: int
    notas: str | None
    created_at: datetime
    updated_at: datetime


class GuardiaListParams(BaseModel):
    """Parámetros de filtro para listar guardias (query params).

    Todos los filtros son opcionales.
    """

    model_config = ConfigDict(extra="forbid")

    asignacion_id: uuid.UUID | None = None
    materia_id: uuid.UUID | None = None
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    creada_desde: datetime | None = None
    creada_hasta: datetime | None = None
