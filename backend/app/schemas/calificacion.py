"""app/schemas/calificacion.py — Schemas Pydantic para calificaciones (C-10)."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.calificacion import OrigenCalificacion


class CalificacionRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    entrada_padron_id: uuid.UUID | None
    materia_id: uuid.UUID
    asignacion_id: uuid.UUID
    actividad: str
    nota_numerica: float | None
    nota_textual: str | None
    aprobado: bool
    origen: OrigenCalificacion
    importado_at: datetime | None


class ActividadDetectada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str
    tipo: str  # "numerica" | "textual"


class CalificacionPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actividades: list[ActividadDetectada]
    warnings: list[str]
    preview: list[dict]


class CalificacionCargarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    asignacion_id: uuid.UUID
    actividades_seleccionadas: list[str] = Field(min_length=1)


class CalificacionCargarResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    importadas: int


class FinalizacionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno_email: str
    actividad: str
