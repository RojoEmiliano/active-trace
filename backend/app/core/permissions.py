"""
app/core/permissions.py — Guard require_permission como FastAPI Dependency (C-04).

Uso en routers:
    from app.core.permissions import require_permission

    @router.get("/ruta")
    async def endpoint(
        _: None = Depends(require_permission("modulo:accion")),
        current_user: Usuario = Depends(get_current_user),
    ):
        ...

Semántica fail-closed: sin permiso explícito → HTTP 403.
El HTTP 401 lo emite únicamente get_current_user (token inválido/ausente).
"""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.usuario import Usuario
from app.services.rbac_service import RBACService


def require_any_permission(*permisos: str) -> Callable:
    """Factory que verifica que el usuario tenga AL MENOS UNO de los permisos dados (OR lógico)."""

    async def _dependency(
        current_user: Usuario = Depends(get_current_user),
        session: AsyncSession = Depends(get_db),
    ) -> None:
        service = RBACService(session)
        for permiso in permisos:
            if await service.tiene_permiso(current_user.id, current_user.tenant_id, permiso):
                return
        raise HTTPException(
            status_code=403,
            detail=f"Permiso insuficiente: se requiere uno de {list(permisos)}",
        )

    return _dependency


def require_permission(permiso: str) -> Callable:
    """Factory que devuelve una FastAPI Dependency que verifica el permiso dado."""

    async def _dependency(
        current_user: Usuario = Depends(get_current_user),
        session: AsyncSession = Depends(get_db),
    ) -> None:
        service = RBACService(session)
        tiene = await service.tiene_permiso(
            current_user.id,
            current_user.tenant_id,
            permiso,
        )
        if not tiene:
            raise HTTPException(
                status_code=403,
                detail=f"Permiso insuficiente: se requiere '{permiso}'",
            )

    return _dependency
