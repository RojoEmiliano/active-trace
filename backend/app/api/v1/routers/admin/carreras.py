"""
app/api/v1/routers/admin/carreras.py — Endpoints ABM de Carrera (C-06).

Todos los endpoints requieren permiso 'estructura:gestionar' (ADMIN únicamente).
El router no contiene lógica de negocio — orquesta CarreraService.

Endpoints:
  POST   /api/v1/admin/carreras/        → crear carrera (201)
  GET    /api/v1/admin/carreras/        → listar carreras (200)
  GET    /api/v1/admin/carreras/{id}    → obtener carrera (200)
  PATCH  /api/v1/admin/carreras/{id}    → actualizar parcial (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.carrera import CarreraEstado
from app.models.usuario import Usuario
from app.schemas.carrera import CarreraCreate, CarreraRead, CarreraUpdate
from app.services.carrera_service import CarreraService

router = APIRouter(prefix="/api/v1/admin/carreras", tags=["admin-estructura"])


@router.post(
    "/",
    response_model=CarreraRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una nueva Carrera",
)
async def crear_carrera(
    body: CarreraCreate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CarreraRead:
    """Crear una nueva Carrera en el tenant del usuario autenticado.

    Requiere permiso 'estructura:gestionar' (rol ADMIN).
    Retorna 409 si ya existe una carrera con el mismo código en el tenant.
    """
    service = CarreraService(session, current_user.tenant_id)
    carrera = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(carrera)
    return CarreraRead.model_validate(carrera)


@router.get(
    "/",
    response_model=list[CarreraRead],
    status_code=status.HTTP_200_OK,
    summary="Listar Carreras del tenant",
)
async def listar_carreras(
    estado: CarreraEstado | None = Query(
        default=None,
        description="Filtrar por estado: Activa o Inactiva",
    ),
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[CarreraRead]:
    """Listar todas las Carreras del tenant.

    Filtro opcional por estado (Activa/Inactiva).
    Solo retorna carreras del tenant del usuario autenticado (aislamiento multi-tenant).
    """
    service = CarreraService(session, current_user.tenant_id)
    carreras = await service.listar(estado=estado)
    return [CarreraRead.model_validate(c) for c in carreras]


@router.get(
    "/{carrera_id}",
    response_model=CarreraRead,
    status_code=status.HTTP_200_OK,
    summary="Obtener una Carrera por ID",
)
async def obtener_carrera(
    carrera_id: uuid.UUID,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CarreraRead:
    """Obtener una Carrera específica por su UUID.

    Retorna 404 si no existe o no pertenece al tenant del usuario autenticado.
    """
    service = CarreraService(session, current_user.tenant_id)
    carrera = await service.obtener(carrera_id)
    return CarreraRead.model_validate(carrera)


@router.patch(
    "/{carrera_id}",
    response_model=CarreraRead,
    status_code=status.HTTP_200_OK,
    summary="Actualizar parcialmente una Carrera",
)
async def actualizar_carrera(
    carrera_id: uuid.UUID,
    body: CarreraUpdate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CarreraRead:
    """Actualizar parcialmente una Carrera (PATCH semántico).

    Solo se actualizan los campos provistos en el body.
    Retorna 404 si no existe, 409 si el nuevo código ya está en uso.
    Registra CARRERA_MODIFICAR en el audit log.
    """
    service = CarreraService(session, current_user.tenant_id)
    carrera = await service.actualizar(carrera_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(carrera)
    return CarreraRead.model_validate(carrera)
