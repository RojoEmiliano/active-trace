"""
app/encuentros/schemas.py — Pydantic schemas para encuentros (C-13).

Tasks 2.1, 2.2, 2.3:
  - SlotEncuentroCreate: cant_semanas ∈ [0,52], fecha_unica requerida si cant_semanas=0
  - SlotEncuentroResponse
  - InstanciaEncuentroUpdate: video_url solo si estado=Realizado
  - InstanciaEncuentroResponse
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import ConfigDict, field_validator, model_validator

from app.models.encuentros import EstadoInstancia, ModalidadEncuentro, TipoEncuentro

try:
    from pydantic import BaseModel
except ImportError:
    raise


class SlotEncuentroCreate(BaseModel):
    """Request schema para crear un SlotEncuentro.

    Reglas (D2):
      - cant_semanas ∈ [0, 52]
      - Si cant_semanas == 0: fecha_unica es obligatorio, fecha_inicio debe ser None
      - Si cant_semanas > 0: fecha_inicio es obligatorio, fecha_unica debe ser None
    """

    model_config = ConfigDict(extra="forbid")

    asignacion_id: uuid.UUID
    tipo: TipoEncuentro
    modalidad: ModalidadEncuentro
    cant_semanas: int
    fecha_inicio: date | None = None
    fecha_unica: date | None = None
    duracion_minutos: int
    titulo: str
    meet_url: str | None = None

    @field_validator("cant_semanas")
    @classmethod
    def validar_cant_semanas(cls, v: int) -> int:
        if v < 0 or v > 52:
            raise ValueError("cant_semanas debe estar en el rango [0, 52]")
        return v

    @model_validator(mode="after")
    def validar_fecha_segun_recurrencia(self) -> "SlotEncuentroCreate":
        if self.cant_semanas == 0:
            if self.fecha_unica is None:
                raise ValueError(
                    "fecha_unica es obligatorio cuando cant_semanas=0 (encuentro único)"
                )
            if self.fecha_inicio is not None:
                raise ValueError(
                    "fecha_inicio debe ser None cuando cant_semanas=0"
                )
        else:
            if self.fecha_inicio is None:
                raise ValueError(
                    "fecha_inicio es obligatorio cuando cant_semanas>0 (encuentro recurrente)"
                )
            if self.fecha_unica is not None:
                raise ValueError(
                    "fecha_unica debe ser None cuando cant_semanas>0"
                )
        return self


class SlotEncuentroResponse(BaseModel):
    """Response schema para SlotEncuentro."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    asignacion_id: uuid.UUID
    tipo: TipoEncuentro
    modalidad: ModalidadEncuentro
    cant_semanas: int
    fecha_inicio: date | None
    fecha_unica: date | None
    duracion_minutos: int
    titulo: str
    meet_url: str | None
    created_at: datetime
    updated_at: datetime


class InstanciaEncuentroUpdate(BaseModel):
    """Request schema para actualizar una InstanciaEncuentro.

    Regla: video_url solo puede establecerse si estado == Realizado.
    """

    model_config = ConfigDict(extra="forbid")

    estado: EstadoInstancia | None = None
    meet_url: str | None = None
    video_url: str | None = None
    comentario: str | None = None

    @model_validator(mode="after")
    def validar_video_url(self) -> "InstanciaEncuentroUpdate":
        if self.video_url is not None and self.estado != EstadoInstancia.realizado:
            raise ValueError(
                "video_url solo puede establecerse cuando estado=Realizado"
            )
        return self


class InstanciaEncuentroResponse(BaseModel):
    """Response schema para InstanciaEncuentro."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    slot_id: uuid.UUID
    fecha_hora: datetime
    estado: EstadoInstancia
    meet_url: str | None
    video_url: str | None
    comentario: str | None
    created_at: datetime
    updated_at: datetime
