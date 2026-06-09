"""
app/schemas/comunicacion.py — DTOs para el módulo de comunicaciones (C-12).

Schemas:
  PlantillaSchema         — asunto + cuerpo con variables {{nombre_alumno}}, {{materia}}, {{comision}}
  PreviewRequestSchema    — plantilla + lista de alumno_ids para previsualización
  PreviewItemSchema       — preview renderizado por alumno
  PreviewResponseSchema   — lista de previews
  ComunicacionCreateSchema — confirmación de envío (post-preview)
  ComunicacionResponseSchema — estado de un mensaje en el panel
  PanelFiltrosSchema      — filtros para consultar el panel de seguimiento
  AprobacionLoteSchema    — aprobar/cancelar lote completo
  AprobacionIndividualSchema — aprobar/cancelar mensaje individual
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.comunicacion import ComunicacionEstado

# Variables permitidas en plantillas (whitelist)
_VARIABLES_PERMITIDAS = {"nombre_alumno", "materia", "comision"}


class PlantillaSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asunto: str = Field(..., min_length=1, max_length=500)
    cuerpo: str = Field(..., min_length=1)


class PreviewRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plantilla: PlantillaSchema
    alumno_ids: list[uuid.UUID] = Field(..., min_length=1)
    materia_id: uuid.UUID


class PreviewItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno_id: uuid.UUID
    nombre_alumno: str
    asunto_renderizado: str
    cuerpo_renderizado: str


class PreviewResponseSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PreviewItemSchema]
    total: int


class ComunicacionCreateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plantilla: PlantillaSchema
    alumno_ids: list[uuid.UUID] = Field(..., min_length=1)
    materia_id: uuid.UUID


class ComunicacionResponseSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    enviado_por_id: uuid.UUID
    materia_id: uuid.UUID
    asunto: str
    estado: ComunicacionEstado
    lote_id: uuid.UUID
    intentos: int
    enviado_at: datetime | None
    created_at: datetime


class PanelFiltrosSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: ComunicacionEstado | None = None
    lote_id: uuid.UUID | None = None
    materia_id: uuid.UUID | None = None
    desde: datetime | None = None
    hasta: datetime | None = None


class AprobacionLoteSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accion: Literal["aprobar", "cancelar"]


class AprobacionIndividualSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accion: Literal["aprobar", "cancelar"]
