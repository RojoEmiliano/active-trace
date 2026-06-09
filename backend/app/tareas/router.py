"""
app/tareas/router.py — Endpoints de tareas internas (C-16).

Endpoints:
  POST   /api/tareas            → crear tarea (tareas:gestionar)
  GET    /api/tareas/mis-tareas → listado propio con filtros (tareas:gestionar)
  GET    /api/tareas            → vista global (tareas:gestionar, COORDINADOR/ADMIN)
  PATCH  /api/tareas/{id}/asignar  → delegar tarea (tareas:gestionar)
  PATCH  /api/tareas/{id}/estado   → cambiar estado (tareas:gestionar)
  POST   /api/tareas/{id}/comentarios → agregar comentario (tareas:gestionar)
  GET    /api/tareas/{id}/comentarios → listar comentarios (tareas:gestionar)

Guards:
  tareas:gestionar — TUTOR, PROFESOR, COORDINADOR, ADMIN

Nota sobre GET /api/tareas (vista global):
  La distinción COORDINADOR/ADMIN vs resto se resuelve en el servicio implícitamente:
  el endpoint requiere el mismo permiso. En una iteración futura se puede agregar
  validación de rol explícita en el router si se necesita granularidad adicional.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.tareas.models import EstadoTarea
from app.tareas.schemas import (
    ComentarioCreate,
    ComentarioListResponse,
    ComentarioResponse,
    TareaAsignarRequest,
    TareaCreate,
    TareaEstadoRequest,
    TareaListResponse,
    TareaResponse,
)
from app.tareas.service import InvalidTransitionError, TareaService

router = APIRouter(prefix="/api/tareas", tags=["tareas"])


# ---------------------------------------------------------------------------
# POST /api/tareas — Crear tarea
# ---------------------------------------------------------------------------

@router.post("/", response_model=TareaResponse, status_code=201)
async def crear_tarea(
    body: TareaCreate,
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TareaResponse:
    service = TareaService(session, current_user.tenant_id)
    tarea = await service.crear_tarea(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(tarea)
    return TareaResponse.model_validate(tarea)


# ---------------------------------------------------------------------------
# GET /api/tareas/mis-tareas — Listado propio
# ---------------------------------------------------------------------------

@router.get("/mis-tareas", response_model=TareaListResponse)
async def mis_tareas(
    estado: EstadoTarea | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TareaListResponse:
    service = TareaService(session, current_user.tenant_id)
    return await service.mis_tareas(
        usuario_id=current_user.id,
        estado=estado,
        materia_id=materia_id,
        page=page,
        page_size=page_size,
    )


# ---------------------------------------------------------------------------
# GET /api/tareas — Vista global (COORDINADOR/ADMIN)
# ---------------------------------------------------------------------------

@router.get("/", response_model=TareaListResponse)
async def listar_tareas(
    asignado_a: uuid.UUID | None = Query(default=None),
    asignado_por: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    estado: EstadoTarea | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TareaListResponse:
    # Verificar que el usuario tiene rol COORDINADOR o ADMIN
    from sqlalchemy import select
    from app.models.rol import Rol
    from app.models.asignacion import Asignacion
    from datetime import date
    from sqlalchemy import or_

    hoy = date.today()
    stmt_roles = (
        select(Rol.nombre)
        .join(Asignacion, Asignacion.rol_id == Rol.id)
        .where(
            Asignacion.usuario_id == current_user.id,
            Asignacion.tenant_id == current_user.tenant_id,
            Asignacion.deleted_at.is_(None),
            Asignacion.desde <= hoy,
            or_(Asignacion.hasta.is_(None), Asignacion.hasta >= hoy),
            Rol.tenant_id == current_user.tenant_id,
            Rol.deleted_at.is_(None),
        )
        .distinct()
    )
    result_roles = await session.execute(stmt_roles)
    nombres_roles = {row[0] for row in result_roles.fetchall()}
    if not nombres_roles.intersection({"COORDINADOR", "ADMIN"}):
        raise HTTPException(
            status_code=403,
            detail="Se requiere rol COORDINADOR o ADMIN para la vista global",
        )

    service = TareaService(session, current_user.tenant_id)
    return await service.listar_todas(
        asignado_a=asignado_a,
        asignado_por=asignado_por,
        materia_id=materia_id,
        estado=estado,
        q=q,
        page=page,
        page_size=page_size,
    )


# ---------------------------------------------------------------------------
# PATCH /api/tareas/{id}/asignar — Delegar tarea
# ---------------------------------------------------------------------------

@router.patch("/{tarea_id}/asignar", response_model=TareaResponse)
async def asignar_tarea(
    tarea_id: uuid.UUID,
    body: TareaAsignarRequest,
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TareaResponse:
    service = TareaService(session, current_user.tenant_id)
    tarea = await service.delegar_tarea(
        tarea_id=tarea_id,
        nuevo_asignado_a=body.asignado_a,
        actor_id=current_user.id,
    )
    await session.commit()
    await session.refresh(tarea)
    return TareaResponse.model_validate(tarea)


# ---------------------------------------------------------------------------
# PATCH /api/tareas/{id}/estado — Cambiar estado
# ---------------------------------------------------------------------------

@router.patch("/{tarea_id}/estado", response_model=TareaResponse)
async def cambiar_estado(
    tarea_id: uuid.UUID,
    body: TareaEstadoRequest,
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TareaResponse:
    service = TareaService(session, current_user.tenant_id)
    try:
        tarea = await service.cambiar_estado(
            tarea_id=tarea_id,
            nuevo_estado=body.estado,
            actor_id=current_user.id,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=422,
            detail=str(e),
        ) from e
    await session.commit()
    await session.refresh(tarea)
    return TareaResponse.model_validate(tarea)


# ---------------------------------------------------------------------------
# POST /api/tareas/{id}/comentarios — Agregar comentario
# ---------------------------------------------------------------------------

@router.post("/{tarea_id}/comentarios", response_model=ComentarioResponse, status_code=201)
async def agregar_comentario(
    tarea_id: uuid.UUID,
    body: ComentarioCreate,
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ComentarioResponse:
    service = TareaService(session, current_user.tenant_id)
    comentario = await service.agregar_comentario(
        tarea_id=tarea_id,
        texto=body.texto,
        autor_id=current_user.id,
    )
    await session.commit()
    await session.refresh(comentario)
    return ComentarioResponse.model_validate(comentario)


# ---------------------------------------------------------------------------
# GET /api/tareas/{id}/comentarios — Listar comentarios
# ---------------------------------------------------------------------------

@router.get("/{tarea_id}/comentarios", response_model=ComentarioListResponse)
async def listar_comentarios(
    tarea_id: uuid.UUID,
    _: None = Depends(require_permission("tareas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ComentarioListResponse:
    service = TareaService(session, current_user.tenant_id)
    return await service.listar_comentarios(tarea_id)
