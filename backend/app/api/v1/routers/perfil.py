"""
app/api/v1/routers/perfil.py — Endpoints de perfil propio del usuario (C-20).

Endpoints:
  GET   /api/v1/perfil  — retorna el perfil del usuario autenticado
  PATCH /api/v1/perfil  — actualiza los campos editables del perfil

Guards:
  - Requiere JWT válido (get_current_user). No requiere permiso específico (D5).
  - Identidad SIEMPRE desde el JWT (regla #8). Nunca desde URL ni body.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.usuario import Usuario
from app.schemas.perfil import PerfilResponse, PerfilUpdateRequest
from app.services.perfil_service import PerfilService

router = APIRouter(prefix="/api/v1/perfil", tags=["perfil"])


@router.get("", response_model=PerfilResponse)
async def get_perfil(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PerfilResponse:
    """Retorna el perfil del usuario autenticado.

    La identidad se obtiene exclusivamente del JWT verificado — nunca
    de parámetros de la solicitud.
    """
    service = PerfilService(session, current_user.tenant_id)
    usuario = await service.get_perfil(current_user.id)
    return PerfilResponse.model_validate(usuario)


@router.patch("", response_model=PerfilResponse)
async def update_perfil(
    body: PerfilUpdateRequest,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PerfilResponse:
    """Actualiza los campos editables del perfil del usuario autenticado.

    Campos de solo lectura (cuil, dni, email) no están en el schema de request.
    `extra='forbid'` rechaza cualquier intento de incluirlos → 422.
    """
    service = PerfilService(session, current_user.tenant_id)
    usuario = await service.update_perfil(current_user.id, body)
    await session.commit()
    await session.refresh(usuario)
    return PerfilResponse.model_validate(usuario)
