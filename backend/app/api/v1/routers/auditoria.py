"""
app/api/v1/routers/auditoria.py — Endpoints del panel de auditoría y métricas (C-19).

Endpoints:
  GET /api/v1/auditoria/panel  → AuditoriaPanelResponseSchema
  GET /api/v1/auditoria/log    → AuditoriaLogResponseSchema
  GET /api/v1/auditoria/estadisticas → AuditoriaLogResponseSchema (últimas N acciones)

Guards: auditoria:ver — ADMIN, COORDINADOR (scope propio), FINANZAS
  - ADMIN: acceso global al tenant
  - COORDINADOR: solo materias donde tiene asignación vigente (D-03)
  - FINANZAS: acceso global al tenant

Reglas de seguridad:
  - Identidad siempre desde JWT (current_user) — nunca de la request body/path (Regla 8)
  - Sin lógica de negocio en el router — todo delega a AuditoriaService (Regla 11)
  - Fail-closed: sin permiso explícito auditoria:ver → 403 (Regla 10)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.auditoria import (
    AuditoriaLogQuerySchema,
    AuditoriaLogResponseSchema,
    AuditoriaPanelQuerySchema,
    AuditoriaPanelResponseSchema,
)
from app.services.auditoria_service import AuditoriaService
from datetime import datetime

router = APIRouter(prefix="/api/v1/auditoria", tags=["auditoria"])


async def _get_rol(current_user: Usuario, session: AsyncSession) -> str:
    """Resuelve el nombre del rol principal del usuario para determinar scope.

    Intenta obtener el rol del usuario consultando sus asignaciones vigentes.
    Si el usuario tiene múltiples roles, se prioriza ADMIN > COORDINADOR > FINANZAS.
    Si no se puede determinar, retorna cadena vacía (scope irrestricto para el servicio).
    """
    from app.repositories.asignacion_repo import AsignacionRepository
    from app.repositories.rol_repo import RolRepository

    asig_repo = AsignacionRepository(session, current_user.tenant_id)
    asignaciones = await asig_repo.list_vigentes(usuario_id=current_user.id)

    if not asignaciones:
        return ""

    rol_repo = RolRepository(session, current_user.tenant_id)
    rol_ids = list({a.rol_id for a in asignaciones})

    nombres = []
    for rol_id in rol_ids:
        rol = await rol_repo.get_by_id(rol_id)
        if rol is not None:
            nombres.append(rol.nombre)

    # Prioridad: ADMIN > FINANZAS > COORDINADOR (mayor scope primero)
    for prioritario in ("ADMIN", "FINANZAS", "COORDINADOR"):
        if prioritario in nombres:
            return prioritario

    return nombres[0] if nombres else ""


@router.get("/panel", response_model=AuditoriaPanelResponseSchema)
async def get_panel(
    fecha_desde: datetime | None = Query(default=None),
    fecha_hasta: datetime | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    usuario_id: uuid.UUID | None = Query(default=None),
    limite: int = Query(default=200, ge=1, le=500),
    _: None = Depends(require_permission("auditoria:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AuditoriaPanelResponseSchema:
    """Panel de métricas: acciones por día, comunicaciones, interacciones y últimas acciones."""
    query_params = AuditoriaPanelQuerySchema(
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        materia_id=materia_id,
        usuario_id=usuario_id,
        limite=limite,
    )
    rol = await _get_rol(current_user, session)
    service = AuditoriaService(session, current_user.tenant_id)
    return await service.get_panel(
        actor_id=current_user.id,
        rol=rol,
        query_params=query_params,
    )


@router.get("/log", response_model=AuditoriaLogResponseSchema)
async def get_log(
    fecha_desde: datetime | None = Query(default=None),
    fecha_hasta: datetime | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    usuario_id: uuid.UUID | None = Query(default=None),
    accion: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: None = Depends(require_permission("auditoria:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AuditoriaLogResponseSchema:
    """Log completo paginado con filtros. Límite máximo 500 registros por página."""
    query_params = AuditoriaLogQuerySchema(
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        materia_id=materia_id,
        usuario_id=usuario_id,
        accion=accion,
        limit=limit,
        offset=offset,
    )
    rol = await _get_rol(current_user, session)
    service = AuditoriaService(session, current_user.tenant_id)
    return await service.get_log(
        actor_id=current_user.id,
        rol=rol,
        query_params=query_params,
    )


@router.get("/estadisticas", response_model=AuditoriaLogResponseSchema)
async def get_estadisticas(
    limite: int = Query(default=200, ge=1, le=500),
    _: None = Depends(require_permission("auditoria:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AuditoriaLogResponseSchema:
    """Últimas N acciones (configurable, defecto 200) ordenadas por fecha_hora DESC."""
    query_params = AuditoriaLogQuerySchema(limit=limite, offset=0)
    rol = await _get_rol(current_user, session)
    service = AuditoriaService(session, current_user.tenant_id)
    return await service.get_log(
        actor_id=current_user.id,
        rol=rol,
        query_params=query_params,
    )
