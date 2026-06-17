"""
app/repositories/usuario_repo.py — Repository for Usuario lookups (C-03 + C-07).

Lookup by email_lookup_hash is cross-tenant (login resolves tenant from the user record).
All other reads are tenant-scoped via BaseRepository.
C-07 adds: list_by_estado, update.
"""
from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usuario import Usuario, UsuarioEstado
from app.repositories.base import BaseRepository


class UsuarioRepository(BaseRepository[Usuario]):
    """Tenant-scoped repository for Usuario.

    Extra method: get_by_email_lookup_hash — global lookup used during login
    to locate the user record before the tenant is known. Once the user is found,
    the tenant_id comes from the record (not from the request).
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Usuario, session, tenant_id)

    async def get_by_email_lookup_hash(self, lookup_hash: str) -> Usuario | None:
        """Find an active user by their email_lookup_hash (global — cross-tenant lookup).

        Used during login where no tenant context exists yet.
        The tenant is resolved from the returned record.

        Args:
            lookup_hash: HMAC-SHA256 of the normalized email (compute_email_lookup_hash).

        Returns:
            The active Usuario if found, None otherwise.
        """
        stmt = select(Usuario).where(
            Usuario.email_lookup_hash == lookup_hash,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_any_tenant(self, user_id: uuid.UUID) -> Usuario | None:
        """Find an active user by id without tenant scope (used by get_current_user).

        The caller validates tenant_id from the JWT claim after retrieval.
        """
        stmt = select(Usuario).where(
            Usuario.id == user_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def save(self, usuario: Usuario) -> Usuario:
        self._session.add(usuario)
        await self._session.flush()
        return usuario

    async def get_by_email_hash(self, email_hash: str) -> Usuario | None:
        """Find an active user by email_lookup_hash scoped to this tenant."""
        stmt = select(Usuario).where(
            Usuario.email_lookup_hash == email_hash,
            Usuario.tenant_id == self._tenant_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_estado(
        self, estado: UsuarioEstado | None = None, search: str | None = None
    ) -> list[Usuario]:
        """List active users of this tenant, optionally filtered by estado and name search."""
        stmt = select(Usuario).where(
            Usuario.tenant_id == self._tenant_id,
            Usuario.deleted_at.is_(None),
        )
        if estado is not None:
            stmt = stmt.where(Usuario.estado == estado)
        if search:
            term = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Usuario.nombre.ilike(term),
                    Usuario.apellidos.ilike(term),
                )
            )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, usuario: Usuario, cambios: dict) -> Usuario:
        for field, value in cambios.items():
            setattr(usuario, field, value)
        self._session.add(usuario)
        return usuario

    async def get_existing_ids(self, user_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        """Retorna el subconjunto de IDs que existen y están activos en este tenant."""
        if not user_ids:
            return set()
        stmt = select(Usuario.id).where(
            Usuario.id.in_(user_ids),
            Usuario.tenant_id == self._tenant_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return {row[0] for row in result.fetchall()}
