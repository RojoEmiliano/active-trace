"""app/schemas/umbral.py — Schemas Pydantic para UmbralMateria (C-10)."""
from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

_DEFAULT_VALORES = ["Satisfactorio", "Supera lo esperado"]


class UmbralMateriaRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    asignacion_id: uuid.UUID
    materia_id: uuid.UUID
    umbral_pct: int
    valores_aprobatorios: list[str]


class UmbralMateriaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asignacion_id: uuid.UUID
    materia_id: uuid.UUID
    umbral_pct: Annotated[int, Field(ge=0, le=100, default=60)] = 60
    valores_aprobatorios: list[str] = Field(default_factory=lambda: list(_DEFAULT_VALORES))


class UmbralMateriaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    umbral_pct: Annotated[int, Field(ge=0, le=100)] | None = None
    valores_aprobatorios: list[str] | None = None


class UmbralMateriaDefault(BaseModel):
    """Retornado cuando no existe umbral configurado."""
    model_config = ConfigDict(extra="forbid")

    id: None = None
    asignacion_id: uuid.UUID
    materia_id: None = None
    umbral_pct: int = 60
    valores_aprobatorios: list[str] = Field(default_factory=lambda: list(_DEFAULT_VALORES))
