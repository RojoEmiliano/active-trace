"""
app/schemas/rbac.py — DTOs de request/response para el módulo RBAC (C-04).

Todos los schemas usan extra='forbid' (regla dura #5).
"""
from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict


class PermisoOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    nombre: str
    descripcion: str | None


class RolCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str
    descripcion: str | None = None


class RolOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    nombre: str
    descripcion: str | None
    permisos: list[PermisoOut] = []


class RolPermisoAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permiso_id: uuid.UUID


class UsuarioRolAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol_id: uuid.UUID
