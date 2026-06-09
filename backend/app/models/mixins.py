"""
app/models/mixins.py — Composable SQLAlchemy 2.0 mixins for domain entities.

Design D2 from design.md: three independent mixins composed per model need.
Every domain entity should inherit:
    (Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin)

The Tenant model itself inherits all EXCEPT TenantMixin (D1: tenants is the isolation root).

Mixins:
  UUIDPrimaryKeyMixin  — UUID v4 PK, generated client-side (known before flush)
  TimestampMixin       — created_at (insert-time), updated_at (auto-updated on change)
  SoftDeleteMixin      — deleted_at nullable (null = active, non-null = soft-deleted)
  TenantMixin          — tenant_id FK -> tenants.id, NOT NULL, indexed

Security invariants:
  - tenant_id is indexed (every domain query filters by it — must not degrade)
  - deleted_at is null on new records (soft delete is the ONLY deletion mechanism)
  - id is generated client-side (available before flush — useful for in-memory relations)
"""
import uuid
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import event


# ---------------------------------------------------------------------------
# UUIDPrimaryKeyMixin
# ---------------------------------------------------------------------------

class UUIDPrimaryKeyMixin:
    """Adds a UUID v4 primary key generated client-side.

    The id is populated immediately on object construction via an __init_subclass__
    hook that registers an 'init' event on the mapper, ensuring uuid4() is called
    during __init__ so the id is available before any flush.

    Column type: UUID (native PostgreSQL UUID type).
    """

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
        sort_order=-100,  # id appears first in the column list
    )

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        @event.listens_for(cls, "init")
        def _set_uuid_default(target, args, kwargs):
            if target.id is None:
                target.id = uuid4()


# ---------------------------------------------------------------------------
# TimestampMixin
# ---------------------------------------------------------------------------

class TimestampMixin:
    """Adds created_at and updated_at timestamp columns.

    - created_at: set to the current UTC time on INSERT; never changes after that.
    - updated_at: set to the current UTC time on INSERT and auto-updated on every UPDATE.

    Both columns are stored as TIMESTAMP WITH TIME ZONE (TIMESTAMPTZ in PostgreSQL).
    server_default / onupdate use database-side now() for consistency across
    application instances, preventing clock skew issues.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        sort_order=90,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        sort_order=91,
    )


# ---------------------------------------------------------------------------
# SoftDeleteMixin
# ---------------------------------------------------------------------------

class SoftDeleteMixin:
    """Adds a nullable deleted_at column for soft-delete semantics.

    - deleted_at = None  → record is active (the default state)
    - deleted_at = <ts>  → record is soft-deleted (timestamp of deletion)

    Physical DELETEs are prohibited by the architecture (ADR audit requirement).
    The BaseRepository filters out deleted records by default.
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        sort_order=92,
    )


# ---------------------------------------------------------------------------
# TenantMixin
# ---------------------------------------------------------------------------

class TenantMixin:
    """Adds tenant_id FK -> tenants.id for row-level multi-tenant isolation.

    Every domain entity that inherits this mixin is scoped to a single tenant.
    The tenant_id column is:
      - NOT NULL: a domain entity without a tenant is invalid.
      - Indexed: every domain query filters by tenant_id — the index is mandatory
        for acceptable performance at scale (ADR-002).
      - Set by BaseRepository from the repository's tenant context, NEVER from
        client-supplied data (rule #8 / rule #9).

    Note: The Tenant model itself does NOT inherit this mixin (D1 — tenants is
    the isolation root and does not reference itself).
    """

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
        sort_order=1,  # appears right after id
    )


# ---------------------------------------------------------------------------
# Public re-exports
# ---------------------------------------------------------------------------

__all__ = [
    "UUIDPrimaryKeyMixin",
    "TimestampMixin",
    "SoftDeleteMixin",
    "TenantMixin",
]
