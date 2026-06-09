"""
app/schemas/perfil.py — DTOs para el módulo de perfil propio (C-20).

Todos los schemas usan `model_config = ConfigDict(extra='forbid')` (regla dura #5).

Schemas:
  PerfilResponse      — respuesta con todos los campos visibles del usuario (GET /api/v1/perfil)
  PerfilUpdateRequest — payload para actualizar campos editables (PATCH /api/v1/perfil)

Campos de solo lectura (excluidos del schema de update):
  - cuil, dni, email (D2 del design.md — nunca modificables vía perfil endpoint)
"""
from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PerfilResponse(BaseModel):
    """Respuesta del perfil del usuario autenticado.

    Incluye todos los campos visibles, incluyendo los de solo lectura.
    El campo `cuil` se expone (ya descifrado) pero no es editable.
    """

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    email: str
    nombre: Optional[str] = None
    apellidos: Optional[str] = None
    banco: Optional[str] = None
    regional: Optional[str] = None
    legajo: Optional[str] = None
    legajo_profesional: Optional[str] = None
    facturador: bool
    cuil: Optional[str] = None
    dni: Optional[str] = None
    cbu: Optional[str] = None
    alias_cbu: Optional[str] = None


class PerfilUpdateRequest(BaseModel):
    """Payload para actualizar el perfil del usuario autenticado.

    Solo campos editables. `cuil`, `dni` y `email` son de solo lectura y
    están ausentes de este schema — `extra='forbid'` rechazará cualquier intento
    de incluirlos en el body (retorna 422).
    """

    model_config = ConfigDict(extra="forbid")

    nombre: Optional[str] = Field(None, max_length=200)
    apellidos: Optional[str] = Field(None, max_length=200)
    banco: Optional[str] = Field(None, max_length=200)
    regional: Optional[str] = Field(None, max_length=200)
    legajo: Optional[str] = Field(None, max_length=100)
    legajo_profesional: Optional[str] = Field(None, max_length=100)
    facturador: Optional[bool] = None
    cbu: Optional[str] = Field(None, max_length=500)
    alias_cbu: Optional[str] = Field(None, max_length=500)
