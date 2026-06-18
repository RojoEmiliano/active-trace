"""app/schemas/asignacion.py — DTOs request/response para Asignacion (C-07)."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class AsignacionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usuario_id: uuid.UUID | None = None
    rol_id: uuid.UUID | None = None
    desde: date
    hasta: date | None = None
    materia_id: uuid.UUID | None = None
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    comisiones: list[str] = []
    responsable_id: uuid.UUID | None = None


class AsignacionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hasta: date | None = None
    comisiones: list[str] | None = None
    responsable_id: uuid.UUID | None = None
    materia_id: uuid.UUID | None = None
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None


class AsignacionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID | None
    rol_id: uuid.UUID | None
    desde: date
    hasta: date | None
    materia_id: uuid.UUID | None
    carrera_id: uuid.UUID | None
    cohorte_id: uuid.UUID | None
    comisiones: list[str]
    responsable_id: uuid.UUID | None
    estado_vigencia: str
    created_at: datetime
    updated_at: datetime


class AsignacionConNombres(BaseModel):
    """AsignacionRead enriquecida con nombres resueltos (LEFT JOIN sobre usuarios, roles, materia)."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID | None
    usuario_nombre: str | None
    usuario_apellidos: str | None
    rol_id: uuid.UUID | None
    rol_nombre: str | None
    desde: date
    hasta: date | None
    materia_id: uuid.UUID | None
    materia_nombre: str | None
    carrera_id: uuid.UUID | None
    cohorte_id: uuid.UUID | None
    comisiones: list[str]
    responsable_id: uuid.UUID | None
    estado_vigencia: str
    created_at: datetime
    updated_at: datetime
