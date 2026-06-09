"""app/schemas/padron.py — Schemas para operaciones de padrón (C-09)."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VersionPadronRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    materia_id: uuid.UUID
    cohorte_id: uuid.UUID
    cargado_por: uuid.UUID
    cargado_at: datetime
    activa: bool


class EntradaPadronRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    version_id: uuid.UUID
    usuario_id: uuid.UUID | None
    nombre: str
    apellidos: str
    comision: str | None


class PadronCargaPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filas: int
    warnings: list[str]
    preview: list[dict]


class PadronVaciarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    cohorte_id: uuid.UUID


class PadronSyncMoodleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    cohorte_id: uuid.UUID
    course_id: int = Field(..., gt=0)
    moodle_base_url: str
    moodle_token: str


class PadronVaciarResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vaciadas: int
