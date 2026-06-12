"""
app/api/v1/routers/admin/cohortes.py — Endpoints ABM de Cohorte (C-06).

Todos los endpoints requieren permiso 'estructura:gestionar' (ADMIN únicamente).
El router no contiene lógica de negocio — orquesta CohorteService.

Endpoints:
  POST   /api/v1/admin/cohortes/        → crear cohorte (201)
  GET    /api/v1/admin/cohortes/        → listar cohortes (200, filtro ?carrera_id=)
  GET    /api/v1/admin/cohortes/{id}    → obtener cohorte (200)
  PATCH  /api/v1/admin/cohortes/{id}    → actualizar parcial (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_any_permission, require_permission
from app.models.cohorte import CohorteEstado
from app.models.usuario import Usuario
from app.schemas.cohorte import CohorteCreate, CohorteRead, CohorteUpdate
from app.services.cohorte_service import CohorteService

router = APIRouter(prefix="/api/v1/admin/cohortes", tags=["admin-estructura"])


@router.post(
    "/",
    response_model=CohorteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una nueva Cohorte",
)
async def crear_cohorte(
    body: CohorteCreate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CohorteRead:
    """Crear una nueva Cohorte en el tenant del usuario autenticado.

    Requiere permiso 'estructura:gestionar' (rol ADMIN).
    Retorna 404 si la carrera referenciada no existe.
    Retorna 422 si la carrera está Inactiva.
    Retorna 409 si ya existe una cohorte con el mismo nombre en esa carrera.
    """
    service = CohorteService(session, current_user.tenant_id)
    cohorte = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(cohorte)
    return CohorteRead.model_validate(cohorte)


@router.get(
    "/",
    response_model=list[CohorteRead],
    status_code=status.HTTP_200_OK,
    summary="Listar Cohortes del tenant",
)
async def listar_cohortes(
    carrera_id: uuid.UUID | None = Query(
        default=None,
        description="Filtrar por UUID de Carrera",
    ),
    estado: CohorteEstado | None = Query(
        default=None,
        description="Filtrar por estado: Activa o Inactiva",
    ),
    _: None = Depends(require_any_permission("estructura:gestionar", "liquidaciones:operar", "equipos:asignar", "comunicacion:enviar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[CohorteRead]:
    """Listar todas las Cohortes del tenant.

    Filtros opcionales por carrera_id y/o estado.
    Solo retorna cohortes del tenant del usuario autenticado.
    """
    service = CohorteService(session, current_user.tenant_id)
    cohortes = await service.listar(carrera_id=carrera_id, estado=estado)
    return [CohorteRead.model_validate(c) for c in cohortes]


@router.get(
    "/{cohorte_id}",
    response_model=CohorteRead,
    status_code=status.HTTP_200_OK,
    summary="Obtener una Cohorte por ID",
)
async def obtener_cohorte(
    cohorte_id: uuid.UUID,
    _: None = Depends(require_any_permission("estructura:gestionar", "liquidaciones:operar", "equipos:asignar", "comunicacion:enviar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CohorteRead:
    """Obtener una Cohorte específica por su UUID.

    Retorna 404 si no existe o no pertenece al tenant del usuario autenticado.
    """
    service = CohorteService(session, current_user.tenant_id)
    cohorte = await service.obtener(cohorte_id)
    return CohorteRead.model_validate(cohorte)


@router.patch(
    "/{cohorte_id}",
    response_model=CohorteRead,
    status_code=status.HTTP_200_OK,
    summary="Actualizar parcialmente una Cohorte",
)
async def actualizar_cohorte(
    cohorte_id: uuid.UUID,
    body: CohorteUpdate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CohorteRead:
    """Actualizar parcialmente una Cohorte (PATCH semántico).

    Solo se actualizan los campos provistos en el body.
    Retorna 404 si no existe, 409 si el nuevo nombre ya está en uso en esa carrera.
    Registra COHORTE_MODIFICAR en el audit log.
    """
    service = CohorteService(session, current_user.tenant_id)
    cohorte = await service.actualizar(cohorte_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(cohorte)
    return CohorteRead.model_validate(cohorte)
