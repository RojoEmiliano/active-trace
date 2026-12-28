"""
app/api/v1/routers/avisos.py — Endpoints de avisos institucionales (C-15).

Endpoints:
  POST   /api/v1/avisos/           → AvisoResponseSchema   [avisos:publicar]
  GET    /api/v1/avisos/           → list[AvisoResponseSchema] [autenticado]
  PUT    /api/v1/avisos/{id}       → AvisoResponseSchema   [avisos:publicar]
  DELETE /api/v1/avisos/{id}       → 204                   [avisos:publicar]
  POST   /api/v1/avisos/{id}/ack   → AckResponseSchema     [autenticado]
  GET    /api/v1/avisos/{id}/acks  → AvisoContadoresSchema [avisos:publicar]

Guards:
  avisos:publicar  — ABM de avisos (COORDINADOR, ADMIN)
  autenticado      — feed + ack (cualquier usuario con JWT válido)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.aviso import (
    AckResponseSchema,
    AvisoContadoresSchema,
    AvisoCreateSchema,
    AvisoResponseSchema,
    AvisoUpdateSchema,
)
from app.services.aviso_service import AvisoService

router = APIRouter(prefix="/api/v1/avisos", tags=["avisos"])


@router.post("/", response_model=AvisoResponseSchema, status_code=status.HTTP_201_CREATED)
async def crear_aviso(
    body: AvisoCreateSchema,
    _: None = Depends(require_permission("avisos:publicar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AvisoResponseSchema:
    """Crea un aviso institucional. Requiere permiso avisos:publicar."""
    service = AvisoService(session, current_user.tenant_id)
    result = await service.crear_aviso(actor_id=current_user.id, data=body)
    await session.commit()
    return result


@router.get("/", response_model=list[AvisoResponseSchema])
async def get_feed(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AvisoResponseSchema]:
    """Retorna el feed de avisos vigentes para el usuario autenticado."""
    service = AvisoService(session, current_user.tenant_id)
    return await service.get_feed(actor_id=current_user.id)


@router.get("/gestion", response_model=list[AvisoResponseSchema])
async def listar_para_gestion(
    _: None = Depends(require_permission("avisos:publicar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AvisoResponseSchema]:
    """Todos los avisos del tenant, también los programados y los dirigidos a otros."""
    service = AvisoService(session, current_user.tenant_id)
    return await service.listar_para_gestion()


@router.put("/{aviso_id}", response_model=AvisoResponseSchema)
async def editar_aviso(
    aviso_id: uuid.UUID,
    body: AvisoUpdateSchema,
    _: None = Depends(require_permission("avisos:publicar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AvisoResponseSchema:
    """Edita un aviso existente del tenant. Requiere permiso avisos:publicar."""
    service = AvisoService(session, current_user.tenant_id)
    result = await service.editar_aviso(
        actor_id=current_user.id,
        aviso_id=aviso_id,
        data=body,
    )
    await session.commit()
    return result


@router.delete("/{aviso_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_aviso(
    aviso_id: uuid.UUID,
    _: None = Depends(require_permission("avisos:publicar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Soft delete de un aviso. Requiere permiso avisos:publicar."""
    service = AvisoService(session, current_user.tenant_id)
    await service.eliminar_aviso(actor_id=current_user.id, aviso_id=aviso_id)
    await session.commit()


@router.post("/{aviso_id}/ack", response_model=AckResponseSchema)
async def confirmar_ack(
    aviso_id: uuid.UUID,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AckResponseSchema:
    """Confirma la lectura de un aviso. Idempotente. Cualquier usuario autenticado."""
    service = AvisoService(session, current_user.tenant_id)
    result = await service.confirmar_ack(actor_id=current_user.id, aviso_id=aviso_id)
    await session.commit()
    return result


@router.get("/{aviso_id}/acks", response_model=AvisoContadoresSchema)
async def get_contadores(
    aviso_id: uuid.UUID,
    _: None = Depends(require_permission("avisos:publicar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AvisoContadoresSchema:
    """Retorna contadores de acks de un aviso. Requiere permiso avisos:publicar."""
    service = AvisoService(session, current_user.tenant_id)
    return await service.get_contadores(actor_id=current_user.id, aviso_id=aviso_id)
