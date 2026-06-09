"""app/schemas/monitores.py — Schemas Pydantic para los monitores de seguimiento (C-11).

DTOs de request (filtros) y respuesta para /api/v1/monitores/*.
Todos usan extra='forbid' para rechazar campos no declarados.
"""
from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class MonitorFiltrosSchema(BaseModel):
    """Filtros opcionales para los endpoints de monitores."""

    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    alumno_nombre: str | None = None
    alumno_email: str | None = None
    comision: str | None = None
    min_actividades: int | None = None
    fecha_desde: date | None = None
    fecha_hasta: date | None = None


class MonitorEntradaSchema(BaseModel):
    """Estado de actividades de un alumno en el monitor."""

    model_config = ConfigDict(extra="forbid")

    entrada_padron_id: uuid.UUID
    nombre: str
    apellidos: str
    comision: str | None
    materia_id: uuid.UUID | None
    total_actividades: int
    aprobadas: int
    reprobadas: int
    sin_calificar: int
    atrasado: bool
