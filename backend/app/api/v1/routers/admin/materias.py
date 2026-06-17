"""
app/api/v1/routers/admin/materias.py — Endpoints ABM de Materia (C-06).

Todos los endpoints requieren permiso 'estructura:gestionar' (ADMIN únicamente).
El router no contiene lógica de negocio — orquesta MateriaService.

Endpoints:
  POST   /api/v1/admin/materias/        → crear materia (201)
  GET    /api/v1/admin/materias/        → listar materias (200, filtro ?estado=)
  GET    /api/v1/admin/materias/{id}    → obtener materia (200)
  PATCH  /api/v1/admin/materias/{id}    → actualizar parcial (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_any_permission, require_permission
from app.models.materia import MateriaEstado
from app.models.usuario import Usuario
from app.schemas.materia import MateriaCreate, MateriaRead, MateriaUpdate
from app.services.materia_service import MateriaService

router = APIRouter(prefix="/api/v1/admin/materias", tags=["admin-estructura"])


@router.post(
    "/",
    response_model=MateriaRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una nueva Materia",
)
async def crear_materia(
    body: MateriaCreate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MateriaRead:
    """Crear una nueva Materia en el catálogo del tenant.

    Requiere permiso 'estructura:gestionar' (rol ADMIN).
    Retorna 409 si ya existe una materia con el mismo código en el tenant.
    """
    service = MateriaService(session, current_user.tenant_id)
    materia = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(materia)
    return MateriaRead.model_validate(materia)


@router.get(
    "/",
    response_model=list[MateriaRead],
    status_code=status.HTTP_200_OK,
    summary="Listar Materias del tenant",
)
async def listar_materias(
    estado: MateriaEstado | None = Query(
        default=None,
        description="Filtrar por estado: Activa o Inactiva",
    ),
    _: None = Depends(require_any_permission("estructura:gestionar", "equipos:asignar", "coloquios:gestionar", "guardias:registrar", "calificaciones:importar", "atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[MateriaRead]:
    """Listar todas las Materias del catálogo del tenant.

    Filtro opcional por estado (Activa/Inactiva).
    Solo retorna materias del tenant del usuario autenticado.
    """
    service = MateriaService(session, current_user.tenant_id)
    materias = await service.listar(estado=estado)
    return [MateriaRead.model_validate(m) for m in materias]


@router.get(
    "/{materia_id}",
    response_model=MateriaRead,
    status_code=status.HTTP_200_OK,
    summary="Obtener una Materia por ID",
)
async def obtener_materia(
    materia_id: uuid.UUID,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MateriaRead:
    """Obtener una Materia específica por su UUID.

    Retorna 404 si no existe o no pertenece al tenant del usuario autenticado.
    """
    service = MateriaService(session, current_user.tenant_id)
    materia = await service.obtener(materia_id)
    return MateriaRead.model_validate(materia)


@router.patch(
    "/{materia_id}",
    response_model=MateriaRead,
    status_code=status.HTTP_200_OK,
    summary="Actualizar parcialmente una Materia",
)
async def actualizar_materia(
    materia_id: uuid.UUID,
    body: MateriaUpdate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MateriaRead:
    """Actualizar parcialmente una Materia (PATCH semántico).

    Solo se actualizan los campos provistos en el body.
    Retorna 404 si no existe, 409 si el nuevo código ya está en uso en el tenant.
    Registra MATERIA_MODIFICAR en el audit log.
    """
    service = MateriaService(session, current_user.tenant_id)
    materia = await service.actualizar(materia_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(materia)
    return MateriaRead.model_validate(materia)
