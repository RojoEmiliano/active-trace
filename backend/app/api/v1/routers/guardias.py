"""
app/api/v1/routers/guardias.py — Endpoints de guardias (C-13).

Task 6.2:
  POST /api/v1/guardias                → registrar guardia (guardias:registrar / TUTOR)
  GET  /api/v1/guardias                → listar (TUTOR: propio; COORD/ADMIN: todo el tenant)
  GET  /api/v1/guardias/export         → exportar CSV (guardias:ver)

Guards:
  guardias:registrar — TUTOR
  guardias:ver       — COORDINADOR, ADMIN

Patrón de escritura: service() → commit() → refresh() → serialize.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.schemas.guardia import GuardiaCreate, GuardiaListParams, GuardiaResponse
from app.services.guardia_service import GuardiaService
from app.models.usuario import Usuario
from app.repositories.asignacion_repo import AsignacionRepository

router = APIRouter(prefix="/api/v1/guardias", tags=["guardias"])


async def _get_asignacion_id(
    current_user: Usuario, session: AsyncSession
) -> uuid.UUID:
    """Obtiene el primer asignacion_id vigente del usuario autenticado."""
    repo = AsignacionRepository(session, current_user.tenant_id)
    asignaciones = await repo.list_vigentes(usuario_id=current_user.id)
    if not asignaciones:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="El usuario no tiene asignaciones vigentes")
    return asignaciones[0].id


@router.post("/", response_model=GuardiaResponse, status_code=201)
async def registrar_guardia(
    body: GuardiaCreate,
    _: None = Depends(require_permission("guardias:registrar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> GuardiaResponse:
    """Registra una guardia de atención para el TUTOR autenticado."""
    asignacion_id = await _get_asignacion_id(current_user, session)
    service = GuardiaService(session, current_user.tenant_id)
    guardia = await service.registrar_guardia(body, asignacion_id, actor_id=current_user.id)
    await session.commit()
    await session.refresh(guardia)
    return GuardiaResponse.model_validate(guardia)


@router.get("/export")
async def exportar_csv(
    asignacion_id: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    creada_desde: str | None = Query(default=None),
    creada_hasta: str | None = Query(default=None),
    _: None = Depends(require_permission("guardias:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Exporta guardias del tenant como CSV descargable."""
    from datetime import datetime

    params = GuardiaListParams(
        asignacion_id=asignacion_id,
        materia_id=materia_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
        creada_desde=datetime.fromisoformat(creada_desde) if creada_desde else None,
        creada_hasta=datetime.fromisoformat(creada_hasta) if creada_hasta else None,
    )
    service = GuardiaService(session, current_user.tenant_id)
    csv_content = await service.exportar_csv(params)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="guardias.csv"'},
    )


@router.get("/", response_model=list[GuardiaResponse])
async def listar_guardias(
    asignacion_id: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    creada_desde: str | None = Query(default=None),
    creada_hasta: str | None = Query(default=None),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[GuardiaResponse]:
    """Lista guardias del tenant.

    TUTOR: solo ve sus propias guardias (scope por asignacion_id).
    COORDINADOR/ADMIN: ven todo el tenant.
    El scope se determina en el service según el permiso.
    """
    from datetime import datetime

    from app.services.rbac_service import RBACService

    rbac = RBACService(session)
    tiene_ver = await rbac.tiene_permiso(
        current_user.id, current_user.tenant_id, "guardias:ver"
    )
    tiene_registrar = await rbac.tiene_permiso(
        current_user.id, current_user.tenant_id, "guardias:registrar"
    )

    if not tiene_ver and not tiene_registrar:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Permiso insuficiente")

    params = GuardiaListParams(
        asignacion_id=asignacion_id,
        materia_id=materia_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
        creada_desde=datetime.fromisoformat(creada_desde) if creada_desde else None,
        creada_hasta=datetime.fromisoformat(creada_hasta) if creada_hasta else None,
    )

    service = GuardiaService(session, current_user.tenant_id)

    # TUTOR solo ve sus propias guardias
    scope_asignacion_id: uuid.UUID | None = None
    if not tiene_ver and tiene_registrar:
        scope_asignacion_id = await _get_asignacion_id(current_user, session)

    return await service.listar_guardias(params, scope_asignacion_id=scope_asignacion_id)
