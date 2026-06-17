"""
app/api/v1/routers/inbox.py — Endpoints de bandeja de mensajes interna (C-20).

Endpoints:
  GET    /api/v1/inbox                                  — lista hilos del usuario autenticado
  POST   /api/v1/inbox                                  → 201 — crea un nuevo hilo
  POST   /api/v1/inbox/{hilo_id}/mensajes               → 201 — agrega mensaje al hilo
  PATCH  /api/v1/inbox/{hilo_id}/mensajes/{mensaje_id}/leer → 200 — marca mensaje como leído

Guards:
  - Requiere JWT válido (get_current_user). No requiere permiso específico.
  - Autorización por participación en el hilo (verificada en el service, D5).
  - tenant_id SIEMPRE del JWT (regla #8/#9).
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.usuario import Usuario
from app.schemas.inbox import (
    DestinatarioRead,
    HiloCreateRequest,
    HiloResponse,
    MensajeCreateRequest,
    MensajeResponse,
)
from app.services.inbox_service import InboxService

router = APIRouter(prefix="/api/v1/inbox", tags=["inbox"])


@router.get("/destinatarios", response_model=list[DestinatarioRead])
async def buscar_destinatarios(
    search: str = Query(default="", min_length=2, max_length=100),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[DestinatarioRead]:
    """Busca usuarios del tenant por nombre/apellido para el autocomplete de destinatarios.

    Accesible a cualquier usuario autenticado — no requiere permiso adicional.
    Solo expone datos no sensibles (id, nombre, apellidos, email descifrado).
    """
    from app.repositories.usuario_repo import UsuarioRepository
    from app.services.usuario_service import UsuarioService

    service = UsuarioService(session, current_user.tenant_id)
    usuarios = await service.listar(search=search)
    return [
        DestinatarioRead(
            id=u.id,
            nombre=u.nombre,
            apellidos=u.apellidos,
            email=u.email,
        )
        for u in usuarios
        if u.id != current_user.id
    ]


@router.get("", response_model=list[HiloResponse])
async def listar_hilos(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[HiloResponse]:
    """Lista todos los hilos activos donde el usuario autenticado es participante."""
    service = InboxService(session, current_user.tenant_id)
    return await service.listar_hilos(current_user.id)


@router.post("", response_model=HiloResponse, status_code=status.HTTP_201_CREATED)
async def crear_hilo(
    body: HiloCreateRequest,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> HiloResponse:
    """Crea un nuevo hilo de mensajes con el primer mensaje y los participantes."""
    service = InboxService(session, current_user.tenant_id)
    result = await service.crear_hilo(current_user.id, body)
    await session.commit()
    return result


@router.post(
    "/{hilo_id}/mensajes",
    response_model=MensajeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def agregar_mensaje(
    hilo_id: uuid.UUID,
    body: MensajeCreateRequest,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MensajeResponse:
    """Agrega un mensaje a un hilo existente.

    El usuario debe ser participante del hilo → 403 si no lo es.
    El hilo no debe estar cerrado → 422 si lo está.
    """
    service = InboxService(session, current_user.tenant_id)
    result = await service.responder_hilo(hilo_id, current_user.id, body)
    await session.commit()
    return result


@router.patch(
    "/{hilo_id}/mensajes/{mensaje_id}/leer",
    response_model=MensajeResponse,
)
async def marcar_leido(
    hilo_id: uuid.UUID,
    mensaje_id: uuid.UUID,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MensajeResponse:
    """Marca un mensaje como leído (idempotente).

    El usuario debe ser participante del hilo → 403 si no lo es.
    Si el mensaje ya estaba leído, retorna sin cambios (idempotente).
    """
    service = InboxService(session, current_user.tenant_id)
    result = await service.marcar_leido(hilo_id, mensaje_id, current_user.id)
    await session.commit()
    return result
