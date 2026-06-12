"""
app/api/v1/routers/rbac.py — Endpoints CRUD del catálogo RBAC (C-04).

Todos los endpoints requieren permiso 'rbac:admin'.
El router no contiene lógica de negocio — solo orquesta RBACService.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_any_permission, require_permission
from app.schemas.rbac import (
    PermisoOut,
    RolCreate,
    RolOut,
    RolPermisoAssign,
)
from app.services.rbac_service import RBACService
from app.core.dependencies import get_current_user
from app.models.usuario import Usuario

router = APIRouter(prefix="/api/v1/rbac", tags=["rbac"])


# ------------------------------------------------------------------ #
# Catálogo de permisos (read-only para administradores)
# ------------------------------------------------------------------ #

@router.get(
    "/permisos",
    response_model=list[PermisoOut],
    status_code=status.HTTP_200_OK,
)
async def list_permisos(
    _: None = Depends(require_permission("rbac:admin")),
    session: AsyncSession = Depends(get_db),
) -> list[PermisoOut]:
    service = RBACService(session)
    permisos = await service.list_permisos()
    return [PermisoOut.model_validate(p) for p in permisos]


# ------------------------------------------------------------------ #
# Gestión de roles
# ------------------------------------------------------------------ #

@router.get(
    "/roles",
    response_model=list[RolOut],
    status_code=status.HTTP_200_OK,
)
async def list_roles(
    _: None = Depends(require_any_permission("rbac:admin", "equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[RolOut]:
    from app.repositories.rol_repo import RolRepository

    service = RBACService(session)
    roles = await service.list_roles(current_user.tenant_id)
    result = []
    for rol in roles:
        repo = RolRepository(session, current_user.tenant_id)
        permisos = await repo.get_permisos(rol.id)
        out = RolOut(
            id=rol.id,
            nombre=rol.nombre,
            descripcion=rol.descripcion,
            permisos=[PermisoOut.model_validate(p) for p in permisos],
        )
        result.append(out)
    return result


@router.post(
    "/roles",
    response_model=RolOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_rol(
    body: RolCreate,
    _: None = Depends(require_permission("rbac:admin")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> RolOut:
    service = RBACService(session)
    rol = await service.create_rol(
        current_user.tenant_id,
        body.nombre,
        body.descripcion,
    )
    await session.commit()
    return RolOut(id=rol.id, nombre=rol.nombre, descripcion=rol.descripcion, permisos=[])


@router.delete(
    "/roles/{rol_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_rol(
    rol_id: uuid.UUID,
    _: None = Depends(require_permission("rbac:admin")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    service = RBACService(session)
    await service.delete_rol(current_user.tenant_id, rol_id)
    await session.commit()


# ------------------------------------------------------------------ #
# Asignación de permisos a roles
# ------------------------------------------------------------------ #

@router.post(
    "/roles/{rol_id}/permisos",
    status_code=status.HTTP_201_CREATED,
)
async def assign_permiso(
    rol_id: uuid.UUID,
    body: RolPermisoAssign,
    _: None = Depends(require_permission("rbac:admin")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    service = RBACService(session)
    await service.add_permiso_a_rol(current_user.tenant_id, rol_id, body.permiso_id)
    await session.commit()
    return {"detail": "Permiso asignado"}


@router.delete(
    "/roles/{rol_id}/permisos/{permiso_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_permiso(
    rol_id: uuid.UUID,
    permiso_id: uuid.UUID,
    _: None = Depends(require_permission("rbac:admin")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    service = RBACService(session)
    await service.remove_permiso_de_rol(current_user.tenant_id, rol_id, permiso_id)
    await session.commit()
