"""
app/repositories/rol_repo.py — Repositorio de roles per-tenant, RolPermiso y resolución RBAC (C-04 + C-07).

Scope de tenant siempre activo en Rol. RolPermiso y UsuarioRol usan soft-delete
(deleted_at IS NULL) para mantener la propiedad audit append-only.
get_permisos_efectivos usa Asignacion con vigencia temporal (C-07).
UsuarioRol se mantiene para compatibilidad pero ya no es la fuente RBAC principal.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.models.permiso import Permiso
from app.models.rol import Rol, RolPermiso
from app.models.usuario_rol import UsuarioRol


def _utcnow() -> datetime:
    """Return the current UTC datetime (timezone-aware). Used for soft-delete timestamps."""
    return datetime.now(timezone.utc)


class RolRepository:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------ #
    # Roles
    # ------------------------------------------------------------------ #

    async def get_all(self) -> list[Rol]:
        result = await self._session.execute(
            select(Rol).where(
                Rol.tenant_id == self._tenant_id,
                Rol.deleted_at.is_(None),
            ).order_by(Rol.nombre)
        )
        return list(result.scalars().all())

    async def get_by_id(self, rol_id: uuid.UUID) -> Rol | None:
        result = await self._session.execute(
            select(Rol).where(
                Rol.id == rol_id,
                Rol.tenant_id == self._tenant_id,
                Rol.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_nombre(self, nombre: str) -> Rol | None:
        result = await self._session.execute(
            select(Rol).where(
                Rol.tenant_id == self._tenant_id,
                Rol.nombre == nombre,
                Rol.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def create(self, nombre: str, descripcion: str | None = None) -> Rol:
        rol = Rol()
        rol.tenant_id = self._tenant_id
        rol.nombre = nombre
        rol.descripcion = descripcion
        self._session.add(rol)
        return rol

    async def soft_delete(self, rol_id: uuid.UUID) -> bool:
        rol = await self.get_by_id(rol_id)
        if rol is None:
            return False
        rol.deleted_at = datetime.now(timezone.utc)
        self._session.add(rol)
        await self._session.flush()
        return True

    # ------------------------------------------------------------------ #
    # RolPermiso
    # ------------------------------------------------------------------ #

    async def get_permisos(self, rol_id: uuid.UUID) -> list[Permiso]:
        result = await self._session.execute(
            select(Permiso)
            .join(RolPermiso, RolPermiso.permiso_id == Permiso.id)
            .where(
                RolPermiso.rol_id == rol_id,
                RolPermiso.deleted_at.is_(None),
            )
            .order_by(Permiso.nombre)
        )
        return list(result.scalars().all())

    async def add_permiso(self, rol_id: uuid.UUID, permiso_id: uuid.UUID) -> RolPermiso:
        rp = RolPermiso()
        rp.rol_id = rol_id
        rp.permiso_id = permiso_id
        self._session.add(rp)
        return rp

    async def remove_permiso(self, rol_id: uuid.UUID, permiso_id: uuid.UUID) -> bool:
        result = await self._session.execute(
            select(RolPermiso).where(
                RolPermiso.rol_id == rol_id,
                RolPermiso.permiso_id == permiso_id,
                RolPermiso.deleted_at.is_(None),
            )
        )
        rp = result.scalar_one_or_none()
        if rp is None:
            return False
        # Soft delete — never hard-delete audit records (rule #13)
        rp.deleted_at = _utcnow()
        self._session.add(rp)
        await self._session.flush()
        return True

    async def has_permiso(self, rol_id: uuid.UUID, permiso_id: uuid.UUID) -> bool:
        result = await self._session.execute(
            select(RolPermiso).where(
                RolPermiso.rol_id == rol_id,
                RolPermiso.permiso_id == permiso_id,
                RolPermiso.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none() is not None

    # ------------------------------------------------------------------ #
    # UsuarioRol
    # ------------------------------------------------------------------ #

    async def asignar_rol(self, usuario_id: uuid.UUID, rol_id: uuid.UUID) -> UsuarioRol:
        ur = UsuarioRol()
        ur.usuario_id = usuario_id
        ur.rol_id = rol_id
        self._session.add(ur)

        # C-07: create Asignacion so get_permisos_efectivos (via Asignacion) sees this role.
        a = Asignacion()
        a.tenant_id = self._tenant_id
        a.usuario_id = usuario_id
        a.rol_id = rol_id
        a.desde = date.today()
        a.comisiones = []
        self._session.add(a)

        return ur

    async def desasignar_rol(self, usuario_id: uuid.UUID, rol_id: uuid.UUID) -> bool:
        result = await self._session.execute(
            select(UsuarioRol).where(
                UsuarioRol.usuario_id == usuario_id,
                UsuarioRol.rol_id == rol_id,
                UsuarioRol.deleted_at.is_(None),
            )
        )
        ur = result.scalar_one_or_none()
        if ur is None:
            return False
        # Soft delete — never hard-delete audit records (rule #13)
        ur.deleted_at = _utcnow()
        self._session.add(ur)
        await self._session.flush()
        return True

    # ------------------------------------------------------------------ #
    # Resolución de permisos efectivos (C-07: via Asignacion con vigencia)
    # ------------------------------------------------------------------ #

    async def get_permisos_efectivos(self, usuario_id: uuid.UUID) -> set[str]:
        """Devuelve el set de nombres de permisos efectivos del usuario en este tenant.

        Fuente: Asignacion vigente (desde <= hoy AND (hasta IS NULL OR hasta >= hoy)).
        Los roles soft-deleted no contribuyen.
        """
        hoy = date.today()
        result = await self._session.execute(
            select(Permiso.nombre)
            .join(RolPermiso, RolPermiso.permiso_id == Permiso.id)
            .join(Rol, Rol.id == RolPermiso.rol_id)
            .join(Asignacion, Asignacion.rol_id == Rol.id)
            .where(
                Asignacion.usuario_id == usuario_id,
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.deleted_at.is_(None),
                Asignacion.desde <= hoy,
                or_(Asignacion.hasta.is_(None), Asignacion.hasta >= hoy),
                Rol.tenant_id == self._tenant_id,
                Rol.deleted_at.is_(None),
                RolPermiso.deleted_at.is_(None),
            )
            .distinct()
        )
        return {row[0] for row in result.fetchall()}
