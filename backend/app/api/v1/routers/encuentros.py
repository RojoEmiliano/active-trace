"""
app/api/v1/routers/encuentros.py — Endpoints de encuentros (C-13).

Task 6.1:
  POST /api/v1/encuentros/slots             → crear slot (recurrente o único)
  GET  /api/v1/encuentros/slots             → listar slots propios
  GET  /api/v1/encuentros/slots/{slot_id}/instancias → instancias del slot
  PUT  /api/v1/encuentros/instancias/{id}   → editar instancia
  GET  /api/v1/encuentros/html              → bloque HTML para aula virtual
  GET  /api/v1/encuentros/admin             → vista admin (encuentros:ver)

Guards:
  encuentros:gestionar — PROFESOR, COORDINADOR
  encuentros:ver       — COORDINADOR, ADMIN

Patrón de escritura: service() → commit() → refresh() → serialize (CarreraService pattern).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.schemas.encuentro import (
    InstanciaEncuentroResponse,
    InstanciaEncuentroUpdate,
    SlotEncuentroCreate,
    SlotEncuentroResponse,
)
from app.services.encuentro_service import EncuentroService
from app.models.encuentros import EstadoInstancia
from app.models.usuario import Usuario
from app.repositories.asignacion_repo import AsignacionRepository

router = APIRouter(prefix="/api/v1/encuentros", tags=["encuentros"])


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


@router.post("/slots", status_code=201)
async def crear_slot(
    body: SlotEncuentroCreate,
    _: None = Depends(require_permission("encuentros:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Crea un slot de encuentro (recurrente o único) junto con sus instancias."""
    service = EncuentroService(session, current_user.tenant_id)
    if body.cant_semanas == 0:
        slot, instancias = await service.crear_slot_unico(body, actor_id=current_user.id)
    else:
        slot, instancias = await service.crear_slot_recurrente(body, actor_id=current_user.id)

    await session.commit()
    await session.refresh(slot)
    for inst in instancias:
        await session.refresh(inst)

    return {
        "slot": SlotEncuentroResponse.model_validate(slot).model_dump(mode="json"),
        "instancias": [
            InstanciaEncuentroResponse.model_validate(i).model_dump(mode="json")
            for i in instancias
        ],
    }


@router.get("/slots", response_model=list[SlotEncuentroResponse])
async def listar_slots(
    _: None = Depends(require_permission("encuentros:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[SlotEncuentroResponse]:
    """Lista los slots propios del docente autenticado."""
    asignacion_id = await _get_asignacion_id(current_user, session)
    service = EncuentroService(session, current_user.tenant_id)
    return await service.listar_slots(asignacion_id)


@router.get(
    "/slots/{slot_id}/instancias",
    response_model=list[InstanciaEncuentroResponse],
)
async def listar_instancias(
    slot_id: uuid.UUID,
    _: None = Depends(require_permission("encuentros:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[InstanciaEncuentroResponse]:
    """Lista las instancias de un slot propio del docente."""
    asignacion_id = await _get_asignacion_id(current_user, session)
    service = EncuentroService(session, current_user.tenant_id)
    return await service.listar_instancias_slot(slot_id, asignacion_id)


@router.put("/instancias/{instancia_id}", response_model=InstanciaEncuentroResponse)
async def editar_instancia(
    instancia_id: uuid.UUID,
    body: InstanciaEncuentroUpdate,
    _: None = Depends(require_permission("encuentros:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> InstanciaEncuentroResponse:
    """Actualiza campos editables de una instancia de encuentro."""
    service = EncuentroService(session, current_user.tenant_id)
    instancia = await service.editar_instancia(instancia_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(instancia)
    return InstanciaEncuentroResponse.model_validate(instancia)


@router.get("/html", response_class=HTMLResponse)
async def generar_html(
    asignacion_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("encuentros:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    """Genera el fragmento HTML con las instancias no canceladas del asignacion_id."""
    service = EncuentroService(session, current_user.tenant_id)
    html = await service.generar_html(asignacion_id)
    return HTMLResponse(content=html, status_code=200)


@router.get("/admin", response_model=list[InstanciaEncuentroResponse])
async def admin_instancias(
    estado: EstadoInstancia | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    asignacion_id: uuid.UUID | None = Query(default=None),
    fecha_desde: str | None = Query(default=None),
    fecha_hasta: str | None = Query(default=None),
    _: None = Depends(require_permission("encuentros:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[InstanciaEncuentroResponse]:
    """Vista admin: todas las instancias del tenant con filtros opcionales."""
    fd = datetime.fromisoformat(fecha_desde) if fecha_desde else None
    fh = datetime.fromisoformat(fecha_hasta) if fecha_hasta else None

    service = EncuentroService(session, current_user.tenant_id)
    return await service.listar_admin(
        materia_id=materia_id,
        estado=estado,
        fecha_desde=fd,
        fecha_hasta=fh,
        asignacion_id=asignacion_id,
    )
