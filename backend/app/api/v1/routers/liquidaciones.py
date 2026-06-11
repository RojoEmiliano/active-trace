"""
app/api/v1/routers/liquidaciones.py — Endpoints de grilla salarial y liquidaciones (C-18).

Endpoints:
  GET    /api/v1/liquidaciones/grilla/base           [liquidaciones:operar]
  POST   /api/v1/liquidaciones/grilla/base           [liquidaciones:operar]
  PATCH  /api/v1/liquidaciones/grilla/base/{id}      [liquidaciones:operar]
  DELETE /api/v1/liquidaciones/grilla/base/{id}      [liquidaciones:operar]
  GET    /api/v1/liquidaciones/grilla/plus           [liquidaciones:operar]
  POST   /api/v1/liquidaciones/grilla/plus           [liquidaciones:operar]
  PATCH  /api/v1/liquidaciones/grilla/plus/{id}      [liquidaciones:operar]
  DELETE /api/v1/liquidaciones/grilla/plus/{id}      [liquidaciones:operar]
  POST   /api/v1/liquidaciones/calcular              [liquidaciones:operar]
  GET    /api/v1/liquidaciones                       [liquidaciones:operar]
  POST   /api/v1/liquidaciones/cerrar                [liquidaciones:cerrar]
  GET    /api/v1/liquidaciones/historial             [liquidaciones:operar]
  GET    /api/v1/liquidaciones/kpis                  [liquidaciones:operar]
"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.liquidacion import (
    CalcularPeriodoRequest,
    CerrarPeriodoRequest,
    HistorialPeriodoOut,
    KpisLiquidacionOut,
    LiquidacionConNombres,
    LiquidacionOut,
    SalarioBaseCreate,
    SalarioBaseOut,
    SalarioBaseUpdate,
    SalarioPlusCreate,
    SalarioPlusOut,
    SalarioPlusUpdate,
)
from app.services.liquidacion_service import LiquidacionService

router = APIRouter(prefix="/api/v1/liquidaciones", tags=["liquidaciones"])


# ------------------------------------------------------------------
# Grilla base
# ------------------------------------------------------------------

@router.get("/grilla/base", response_model=list[SalarioBaseOut])
async def listar_grilla_base(
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[SalarioBaseOut]:
    service = LiquidacionService(session, current_user.tenant_id)
    return await service.listar_grilla_base()


@router.post("/grilla/base", response_model=SalarioBaseOut, status_code=status.HTTP_201_CREATED)
async def crear_grilla_base(
    body: SalarioBaseCreate,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> SalarioBaseOut:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.crear_grilla_base(actor_id=current_user.id, data=body)
    await session.commit()
    return result


@router.patch("/grilla/base/{obj_id}", response_model=SalarioBaseOut)
async def actualizar_grilla_base(
    obj_id: uuid.UUID,
    body: SalarioBaseUpdate,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> SalarioBaseOut:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.actualizar_grilla_base(
        actor_id=current_user.id, obj_id=obj_id, data=body
    )
    await session.commit()
    return result


@router.delete("/grilla/base/{obj_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_grilla_base(
    obj_id: uuid.UUID,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    service = LiquidacionService(session, current_user.tenant_id)
    await service.eliminar_grilla_base(actor_id=current_user.id, obj_id=obj_id)
    await session.commit()


# ------------------------------------------------------------------
# Grilla plus
# ------------------------------------------------------------------

@router.get("/grilla/plus", response_model=list[SalarioPlusOut])
async def listar_grilla_plus(
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[SalarioPlusOut]:
    service = LiquidacionService(session, current_user.tenant_id)
    return await service.listar_grilla_plus()


@router.post("/grilla/plus", response_model=SalarioPlusOut, status_code=status.HTTP_201_CREATED)
async def crear_grilla_plus(
    body: SalarioPlusCreate,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> SalarioPlusOut:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.crear_grilla_plus(actor_id=current_user.id, data=body)
    await session.commit()
    return result


@router.patch("/grilla/plus/{obj_id}", response_model=SalarioPlusOut)
async def actualizar_grilla_plus(
    obj_id: uuid.UUID,
    body: SalarioPlusUpdate,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> SalarioPlusOut:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.actualizar_grilla_plus(
        actor_id=current_user.id, obj_id=obj_id, data=body
    )
    await session.commit()
    return result


@router.delete("/grilla/plus/{obj_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_grilla_plus(
    obj_id: uuid.UUID,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    service = LiquidacionService(session, current_user.tenant_id)
    await service.eliminar_grilla_plus(actor_id=current_user.id, obj_id=obj_id)
    await session.commit()


# ------------------------------------------------------------------
# Liquidaciones
# ------------------------------------------------------------------

@router.post("/calcular", response_model=list[LiquidacionOut])
async def calcular_periodo(
    body: CalcularPeriodoRequest,
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[LiquidacionOut]:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.calcular_periodo(actor_id=current_user.id, req=body)
    await session.commit()
    return result


@router.get("/", response_model=list[LiquidacionConNombres])
async def listar_liquidaciones(
    cohorte_id: uuid.UUID = Query(...),
    periodo: str = Query(...),
    usuario_id: Optional[uuid.UUID] = Query(None),
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[LiquidacionConNombres]:
    service = LiquidacionService(session, current_user.tenant_id)
    return await service.listar_liquidaciones(
        cohorte_id=cohorte_id, periodo=periodo, usuario_id=usuario_id
    )


@router.post("/cerrar", response_model=dict)
async def cerrar_periodo(
    body: CerrarPeriodoRequest,
    _: None = Depends(require_permission("liquidaciones:cerrar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    service = LiquidacionService(session, current_user.tenant_id)
    result = await service.cerrar_periodo(actor_id=current_user.id, req=body)
    await session.commit()
    return result


@router.get("/historial", response_model=list[HistorialPeriodoOut])
async def get_historial(
    cohorte_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[HistorialPeriodoOut]:
    service = LiquidacionService(session, current_user.tenant_id)
    return await service.get_historial(cohorte_id=cohorte_id)


@router.get("/kpis", response_model=KpisLiquidacionOut)
async def get_kpis(
    cohorte_id: uuid.UUID = Query(...),
    periodo: str = Query(...),
    _: None = Depends(require_permission("liquidaciones:operar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> KpisLiquidacionOut:
    service = LiquidacionService(session, current_user.tenant_id)
    return await service.get_kpis(cohorte_id=cohorte_id, periodo=periodo)
