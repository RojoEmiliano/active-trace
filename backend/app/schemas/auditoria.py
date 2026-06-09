"""
app/schemas/auditoria.py — DTOs para el módulo de auditoría y métricas (C-19).

Schemas:
  AuditoriaLogItemSchema          — un registro individual de audit_log
  AuditoriaLogResponseSchema      — log paginado con total
  AccionesPorDiaSchema            — agregación de acciones por día
  ComunicacionPorDocenteSchema    — estado de comunicaciones por docente
  InteraccionDocenteMateriaSchema — interacciones por docente × materia
  AuditoriaPanelResponseSchema    — respuesta completa del panel (4 secciones)
  AuditoriaPanelQuerySchema       — query params para GET /panel
  AuditoriaLogQuerySchema         — query params para GET /log
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# 1.1 / 1.2  — Registro individual y log paginado
# ---------------------------------------------------------------------------


class AuditoriaLogItemSchema(BaseModel):
    """Un registro individual del audit_log."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    fecha_hora: datetime
    actor_id: uuid.UUID
    impersonado_id: uuid.UUID | None
    materia_id: uuid.UUID | None
    accion: str
    detalle: dict[str, Any] | None
    filas_afectadas: int
    ip: str | None
    user_agent: str | None


class AuditoriaLogResponseSchema(BaseModel):
    """Log completo paginado."""

    model_config = ConfigDict(extra="forbid")

    items: list[AuditoriaLogItemSchema]
    total: int


# ---------------------------------------------------------------------------
# 1.3 / 1.4 / 1.5  — Secciones de métricas del panel
# ---------------------------------------------------------------------------


class AccionesPorDiaSchema(BaseModel):
    """Acciones agrupadas por día."""

    model_config = ConfigDict(extra="forbid")

    fecha: date
    total: int


class ComunicacionPorDocenteSchema(BaseModel):
    """Estado de comunicaciones agrupado por docente."""

    model_config = ConfigDict(extra="forbid")

    actor_id: uuid.UUID
    estado_comunicacion: str
    total: int


class InteraccionDocenteMateriaSchema(BaseModel):
    """Interacciones agrupadas por docente × materia × acción."""

    model_config = ConfigDict(extra="forbid")

    actor_id: uuid.UUID
    materia_id: uuid.UUID | None
    accion: str
    total: int


# ---------------------------------------------------------------------------
# 1.6  — Respuesta completa del panel
# ---------------------------------------------------------------------------


class AuditoriaPanelResponseSchema(BaseModel):
    """Respuesta del endpoint GET /api/v1/auditoria/panel."""

    model_config = ConfigDict(extra="forbid")

    acciones_por_dia: list[AccionesPorDiaSchema]
    comunicaciones_por_docente: list[ComunicacionPorDocenteSchema]
    interacciones_por_docente_materia: list[InteraccionDocenteMateriaSchema]
    ultimas_acciones: list[AuditoriaLogItemSchema]


# ---------------------------------------------------------------------------
# 1.7  — Query params
# ---------------------------------------------------------------------------


class AuditoriaPanelQuerySchema(BaseModel):
    """Filtros opcionales para GET /api/v1/auditoria/panel."""

    model_config = ConfigDict(extra="forbid")

    fecha_desde: datetime | None = None
    fecha_hasta: datetime | None = None
    materia_id: uuid.UUID | None = None
    usuario_id: uuid.UUID | None = None
    limite: int = Field(default=200, ge=1, le=500)


class AuditoriaLogQuerySchema(BaseModel):
    """Filtros y paginación para GET /api/v1/auditoria/log."""

    model_config = ConfigDict(extra="forbid")

    fecha_desde: datetime | None = None
    fecha_hasta: datetime | None = None
    materia_id: uuid.UUID | None = None
    usuario_id: uuid.UUID | None = None
    accion: str | None = None
    limit: int = Field(default=200, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
