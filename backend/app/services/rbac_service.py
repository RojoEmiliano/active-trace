"""
app/services/rbac_service.py — Lógica de negocio RBAC (C-04).

Regla de arquitectura: este servicio NO accede a la DB directamente.
Todo acceso a datos va vía RolRepository o PermisoRepository.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.permiso import Permiso
from app.models.rol import Rol
from app.repositories.permiso_repo import PermisoRepository
from app.repositories.rol_repo import RolRepository


class RBACService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------ #
    # Resolución de permisos
    # ------------------------------------------------------------------ #

    async def get_permisos_efectivos(
        self, usuario_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> set[str]:
        repo = RolRepository(self._session, tenant_id)
        return await repo.get_permisos_efectivos(usuario_id)

    async def tiene_permiso(
        self, usuario_id: uuid.UUID, tenant_id: uuid.UUID, permiso: str
    ) -> bool:
        efectivos = await self.get_permisos_efectivos(usuario_id, tenant_id)
        return permiso in efectivos

    # ------------------------------------------------------------------ #
    # Catálogo de permisos
    # ------------------------------------------------------------------ #

    async def list_permisos(self) -> list[Permiso]:
        repo = PermisoRepository(self._session)
        return await repo.get_all()

    # ------------------------------------------------------------------ #
    # Gestión de roles
    # ------------------------------------------------------------------ #

    async def list_roles(self, tenant_id: uuid.UUID) -> list[Rol]:
        repo = RolRepository(self._session, tenant_id)
        return await repo.get_all()

    async def create_rol(
        self,
        tenant_id: uuid.UUID,
        nombre: str,
        descripcion: str | None = None,
    ) -> Rol:
        repo = RolRepository(self._session, tenant_id)
        existing = await repo.get_by_nombre(nombre)
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Ya existe un rol con nombre '{nombre}' en este tenant",
            )
        rol = await repo.create(nombre, descripcion)
        await self._session.flush()
        return rol

    async def delete_rol(self, tenant_id: uuid.UUID, rol_id: uuid.UUID) -> None:
        repo = RolRepository(self._session, tenant_id)
        deleted = await repo.soft_delete(rol_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Rol no encontrado")

    # ------------------------------------------------------------------ #
    # Asignación de permisos a roles
    # ------------------------------------------------------------------ #

    async def add_permiso_a_rol(
        self,
        tenant_id: uuid.UUID,
        rol_id: uuid.UUID,
        permiso_id: uuid.UUID,
    ) -> None:
        rol_repo = RolRepository(self._session, tenant_id)
        perm_repo = PermisoRepository(self._session)

        rol = await rol_repo.get_by_id(rol_id)
        if rol is None:
            raise HTTPException(status_code=404, detail="Rol no encontrado")

        permiso = await perm_repo.get_by_id(permiso_id)
        if permiso is None:
            raise HTTPException(
                status_code=422, detail="Permiso no existe en el catálogo del sistema"
            )

        already = await rol_repo.has_permiso(rol_id, permiso_id)
        if already:
            return  # idempotente — ya asignado, no es error

        await rol_repo.add_permiso(rol_id, permiso_id)
        await self._session.flush()

    async def remove_permiso_de_rol(
        self,
        tenant_id: uuid.UUID,
        rol_id: uuid.UUID,
        permiso_id: uuid.UUID,
    ) -> None:
        rol_repo = RolRepository(self._session, tenant_id)

        rol = await rol_repo.get_by_id(rol_id)
        if rol is None:
            raise HTTPException(status_code=404, detail="Rol no encontrado")

        removed = await rol_repo.remove_permiso(rol_id, permiso_id)
        if not removed:
            raise HTTPException(
                status_code=404, detail="Permiso no está asignado a este rol"
            )
        await self._session.flush()

    # ------------------------------------------------------------------ #
    # Asignación de roles a usuarios
    # ------------------------------------------------------------------ #

    async def asignar_rol_a_usuario(
        self,
        tenant_id: uuid.UUID,
        usuario_id: uuid.UUID,
        rol_id: uuid.UUID,
    ) -> None:
        repo = RolRepository(self._session, tenant_id)
        rol = await repo.get_by_id(rol_id)
        if rol is None:
            raise HTTPException(status_code=404, detail="Rol no encontrado")
        await repo.asignar_rol(usuario_id, rol_id)
        await self._session.flush()
