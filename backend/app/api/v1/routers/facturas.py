"""
app/api/v1/routers/facturas.py — Endpoints de facturas de docentes (C-18).

Endpoints:
  GET    /api/v1/facturas               [facturas:gestionar]
  POST   /api/v1/facturas               [facturas:gestionar]
  PATCH  /api/v1/facturas/{id}/estado   [facturas:gestionar]
  DELETE /api/v1/facturas/{id}          [facturas:gestionar]
"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.factura import FacturaEstado
from app.models.usuario import Usuario
from app.schemas.factura import FacturaConNombres, FacturaCreate, FacturaEstadoUpdate, FacturaOut
from app.services.factura_service import FacturaService

router = APIRouter(prefix="/api/v1/facturas", tags=["facturas"])


@router.get("/", response_model=list[FacturaConNombres])
async def listar_facturas(
    usuario_id: Optional[uuid.UUID] = Query(None),
    estado: Optional[FacturaEstado] = Query(None),
    periodo: Optional[str] = Query(None),
    _: None = Depends(require_permission("facturas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[FacturaConNombres]:
    service = FacturaService(session, current_user.tenant_id)
    return await service.listar(usuario_id=usuario_id, estado=estado, periodo=periodo)


@router.post("/", response_model=FacturaOut, status_code=status.HTTP_201_CREATED)
async def crear_factura(
    body: FacturaCreate,
    _: None = Depends(require_permission("facturas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FacturaOut:
    service = FacturaService(session, current_user.tenant_id)
    result = await service.crear(actor_id=current_user.id, data=body)
    await session.commit()
    return result


@router.patch("/{factura_id}/estado", response_model=FacturaOut)
async def cambiar_estado_factura(
    factura_id: uuid.UUID,
    body: FacturaEstadoUpdate,
    _: None = Depends(require_permission("facturas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FacturaOut:
    service = FacturaService(session, current_user.tenant_id)
    result = await service.cambiar_estado(
        actor_id=current_user.id, factura_id=factura_id, data=body
    )
    await session.commit()
    return result


@router.delete("/{factura_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_factura(
    factura_id: uuid.UUID,
    _: None = Depends(require_permission("facturas:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    service = FacturaService(session, current_user.tenant_id)
    await service.eliminar(actor_id=current_user.id, factura_id=factura_id)
    await session.commit()
