"""
app/repositories/base.py — Generic tenant-scoped repository (D3 from design.md).

BaseRepository[ModelT] provides the single, audited path to read or write domain
data. The tenant scope is ON by default — callers cannot "forget" it.

Architecture rules enforced here:
  - Rule #8: tenant identity comes from the repository context (server-side),
    NEVER from a client-supplied parameter.
  - Rule #9: every query filters by tenant_id AND deleted_at IS NULL by default.
  - Rule #13: soft delete is the only deletion mechanism; no physical DELETE.
  - Rule #11: Services use Repository; never raw session access.

API:
  get_by_id(id)         → ModelT | None   (scoped)
  list(...)             → list[ModelT]     (scoped)
  add(entity)           → ModelT          (stamps tenant_id; rejects cross-tenant)
  soft_delete(id)       → bool            (sets deleted_at; no DELETE)
  exists(id)            → bool            (scoped)

Bypass note (D3):
  Queries that intentionally bypass the tenant scope (e.g. platform-level ops,
  the Tenant repo itself) must use a subclass or a separate, explicitly-named
  method. There is no `unscoped=True` flag on the default API — absence of scope
  is a bug, not a feature.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mixins import SoftDeleteMixin, TenantMixin, UUIDPrimaryKeyMixin

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """Generic tenant-scoped repository.

    Every instance is bound to a single tenant. All reads are automatically
    filtered by tenant_id and deleted_at IS NULL. Writes stamp the tenant_id
    from the context and reject cross-tenant attempts.

    Usage (in a Service):
        repo = BaseRepository(UserModel, session, tenant_id_from_jwt)
        user = await repo.get_by_id(some_uuid)

    Args:
        model: The SQLAlchemy ORM model class.
        session: The async database session for this request.
        tenant_id: The tenant context resolved server-side from the JWT claim
                   (or, in C-02 tests, provided directly). NEVER from a client
                   request body or URL parameter.
    """

    def __init__(
        self,
        model: type[ModelT],
        session: AsyncSession,
        tenant_id: uuid.UUID,
    ) -> None:
        self._model = model
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # Read operations — all tenant-scoped and soft-delete-filtered
    # ------------------------------------------------------------------

    async def get_by_id(self, id: uuid.UUID) -> ModelT | None:
        """Return the entity with the given id if it belongs to this tenant
        and has not been soft-deleted. Returns None otherwise.

        Never raises — a missing or cross-tenant id returns None, not an exception.
        """
        stmt = (
            select(self._model)
            .where(
                self._model.id == id,
                self._model.tenant_id == self._tenant_id,
                self._model.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list(self) -> list[ModelT]:
        """Return all active (not soft-deleted) entities for this tenant.

        Returns an empty list if no entities exist — never returns entities
        from another tenant.
        """
        stmt = (
            select(self._model)
            .where(
                self._model.tenant_id == self._tenant_id,
                self._model.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def exists(self, id: uuid.UUID) -> bool:
        """Return True if an active entity with the given id exists for this tenant."""
        entity = await self.get_by_id(id)
        return entity is not None

    # ------------------------------------------------------------------
    # Write operations — tenant_id stamped from context
    # ------------------------------------------------------------------

    async def add(self, entity: ModelT) -> ModelT:
        """Persist a new entity, stamping its tenant_id from the repository context.

        The entity's tenant_id is ALWAYS set from the repository context (server-side).
        If the entity already carries a tenant_id that differs from this repository's
        context, the operation is rejected with a ValueError — this is a defense
        against cross-tenant write bugs (rule #9).

        Args:
            entity: An unsaved ORM instance. Must not have a tenant_id from a
                    different tenant.

        Returns:
            The entity with tenant_id stamped (same object, mutated in place).

        Raises:
            ValueError: If entity.tenant_id is already set to a different tenant.
        """
        current_tenant_id = getattr(entity, "tenant_id", None)

        # Defense: reject if a different tenant_id is already on the object
        if (
            current_tenant_id is not None
            and current_tenant_id != uuid.UUID(int=0)
            and current_tenant_id != self._tenant_id
        ):
            raise ValueError(
                f"cross-tenant write rejected: entity.tenant_id={current_tenant_id} "
                f"does not match repository context tenant_id={self._tenant_id}. "
                "Never set tenant_id from client-supplied data."
            )

        # Stamp the tenant_id from the context (overwrite None / zero UUID)
        entity.tenant_id = self._tenant_id
        self._session.add(entity)
        return entity

    async def soft_delete(self, id: uuid.UUID) -> bool:
        """Soft-delete the entity with the given id, if it belongs to this tenant.

        Sets `deleted_at` to the current UTC time. Does NOT issue a physical
        SQL DELETE (rule #13 — audit append-only, no hard deletes).

        Returns True if the entity was found and soft-deleted, False if not found
        (including if it belongs to another tenant or is already deleted).
        """
        entity = await self.get_by_id(id)
        if entity is None:
            return False
        entity.deleted_at = datetime.now(timezone.utc)
        self._session.add(entity)
        return True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @property
    def tenant_id(self) -> uuid.UUID:
        """The tenant context of this repository (read-only)."""
        return self._tenant_id
