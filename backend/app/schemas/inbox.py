"""
app/schemas/inbox.py — DTOs para el módulo de bandeja de mensajes interna (C-20).

Todos los schemas usan `model_config = ConfigDict(extra='forbid')` (regla dura #5).

Schemas:
  HiloResponse          — respuesta de un hilo con su último mensaje y conteo no leídos
  HiloCreateRequest     — payload para crear un nuevo hilo (asunto + primer mensaje + destinatarios)
  MensajeResponse       — respuesta de un mensaje individual
  MensajeCreateRequest  — payload para agregar un mensaje a un hilo existente
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MensajeResponse(BaseModel):
    """Respuesta de un mensaje individual dentro de un hilo."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    hilo_id: uuid.UUID
    autor_id: uuid.UUID
    autor_nombre: Optional[str] = None
    autor_apellidos: Optional[str] = None
    cuerpo: str
    leido_at: Optional[datetime] = None
    created_at: datetime


class HiloResponse(BaseModel):
    """Respuesta de un hilo de mensajes con datos de último mensaje y no leídos."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    asunto: str
    creado_por: uuid.UUID
    cerrado: bool
    created_at: datetime
    mensajes: list[MensajeResponse] = Field(default_factory=list)
    no_leidos: int = 0


class HiloCreateRequest(BaseModel):
    """Payload para crear un nuevo hilo de mensajes.

    El primer mensaje se envía junto con la creación del hilo.
    Los destinatarios son una lista de user IDs del mismo tenant.
    """

    model_config = ConfigDict(extra="forbid")

    asunto: str = Field(..., min_length=1, max_length=500)
    cuerpo: str = Field(..., min_length=1, description="Cuerpo del primer mensaje del hilo")
    destinatarios: list[uuid.UUID] = Field(
        ...,
        min_length=1,
        description="Lista de user IDs del tenant que participarán en el hilo",
    )


class MensajeCreateRequest(BaseModel):
    """Payload para agregar un mensaje a un hilo existente."""

    model_config = ConfigDict(extra="forbid")

    cuerpo: str = Field(..., min_length=1, description="Cuerpo del mensaje")


class DestinatarioRead(BaseModel):
    """Perfil mínimo de usuario para el autocomplete de destinatarios en inbox.

    Solo expone datos no sensibles — excluye DNI, CBU, CUIL, banco, etc.
    Accesible a cualquier usuario autenticado del tenant.
    """

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    nombre: str | None
    apellidos: str | None
    email: str
