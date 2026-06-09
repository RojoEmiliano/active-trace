"""
app/api/v1/routers/monitores.py — Endpoints de monitores de seguimiento (C-11).

Endpoints:
  GET /api/v1/monitores/general      → list[MonitorEntradaSchema]  (solo COORDINADOR/ADMIN)
  GET /api/v1/monitores/seguimiento  → list[MonitorEntradaSchema]  (todos con atrasados:ver)

Guard: ambos requieren 'atrasados:ver'.
La restricción de rol para /general se verifica en MonitorService (retorna 403 si no es COORD/ADMIN).
El filtro de fechas en /seguimiento aplica solo para COORDINADOR/ADMIN (ignorado silenciosamente en otros roles).
"""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.monitores import MonitorEntradaSchema, MonitorFiltrosSchema
from app.services.monitor_service import MonitorService

router = APIRouter(prefix="/api/v1/monitores", tags=["monitores"])


async def _get_rol_nombre(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> str:
    """Resuelve el nombre del primer rol vigente del usuario (para lógica de negocio)."""
    from app.repositories.rol_repo import RolRepository
    from app.repositories.asignacion_repo import AsignacionRepository
    from datetime import date as date_cls

    asig_repo = AsignacionRepository(session, current_user.tenant_id)
    asignaciones = await asig_repo.list_vigentes(current_user.id)

    if not asignaciones:
        return ""

    rol_repo = RolRepository(session, current_user.tenant_id)
    for asig in asignaciones:
        rol = await rol_repo.get_by_id(asig.rol_id)
        if rol:
            return rol.nombre.upper()

    return ""


@router.get("/general", response_model=list[MonitorEntradaSchema])
async def get_monitor_general(
    materia_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    alumno_nombre: str | None = Query(default=None),
    comision: str | None = Query(default=None),
    fecha_desde: date | None = Query(default=None),
    fecha_hasta: date | None = Query(default=None),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    rol_nombre: str = Depends(_get_rol_nombre),
) -> list[MonitorEntradaSchema]:
    """Vista transversal de todos los alumnos del tenant (solo COORDINADOR/ADMIN).

    Eleva 403 si el usuario tiene un rol diferente.
    """
    filtros = MonitorFiltrosSchema(
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        alumno_nombre=alumno_nombre,
        comision=comision,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )
    service = MonitorService(session, current_user.tenant_id)
    return await service.get_monitor_general(rol_nombre, filtros)


@router.get("/seguimiento", response_model=list[MonitorEntradaSchema])
async def get_monitor_seguimiento(
    materia_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    alumno_nombre: str | None = Query(default=None),
    alumno_email: str | None = Query(default=None),
    comision: str | None = Query(default=None),
    min_actividades: int | None = Query(default=None),
    fecha_desde: date | None = Query(default=None),
    fecha_hasta: date | None = Query(default=None),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    rol_nombre: str = Depends(_get_rol_nombre),
) -> list[MonitorEntradaSchema]:
    """Vista del estado de actividades de los alumnos asignados al usuario.

    Filtro de fechas activo solo para COORDINADOR/ADMIN (F2.9).
    Para TUTOR/PROFESOR, los parámetros de fecha se ignoran silenciosamente.
    """
    filtros = MonitorFiltrosSchema(
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        alumno_nombre=alumno_nombre,
        alumno_email=alumno_email,
        comision=comision,
        min_actividades=min_actividades,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )
    service = MonitorService(session, current_user.tenant_id)
    return await service.get_monitor_seguimiento(
        current_user.id, rol_nombre, filtros
    )
