"""app/schemas/equipo.py — Schemas para operaciones de equipo docente (C-08)."""
from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class EquipoAsignacionMasivaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usuario_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=50)
    rol_id: uuid.UUID
    materia_id: uuid.UUID | None = None
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    comisiones: list[str] = Field(default_factory=list)
    desde: date
    hasta: date | None = None
    responsable_id: uuid.UUID | None = None


class EquipoClonarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id_origen: uuid.UUID
    carrera_id_origen: uuid.UUID
    cohorte_id_origen: uuid.UUID
    materia_id_destino: uuid.UUID
    carrera_id_destino: uuid.UUID
    cohorte_id_destino: uuid.UUID
    desde_nuevo: date
    hasta_nuevo: date | None = None


class EquipoVigenciaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    carrera_id: uuid.UUID
    cohorte_id: uuid.UUID
    desde: date | None = None
    hasta: date | None = None


class EquipoVigenciaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actualizadas: int
