"""
core/tenancy.py — Multi-tenancy infrastructure for activia-trace (C-02).

Responsibilities (C-02):
  - Re-export the composable domain mixins (UUIDPrimaryKeyMixin, TimestampMixin,
    SoftDeleteMixin, TenantMixin) for convenience. Domain models import from here.
  - Provide resolve_tenant(): a base resolver that validates and returns a tenant_id
    given a UUID already extracted server-side. The actual JWT extraction and
    tenant resolution from claims is C-03 — this module only provides the
    validation and lookup mechanics.

C-03 scope (NOT implemented here — reserved):
  - Extracting the tenant_id claim from a verified JWT (that's in core/security.py C-03
    and core/dependencies.py get_tenant dependency).
  - Full FastAPI Depends(get_tenant) chain.

Design D3 note:
  Tenant identity MUST always come from the server side (rule #8). This module
  provides the building blocks; the dependency `get_tenant` in dependencies.py
  will call resolve_tenant() once JWT verification is in place (C-03).
"""
import uuid
from typing import TYPE_CHECKING

# ---------------------------------------------------------------------------
# Re-export composable domain mixins
# ---------------------------------------------------------------------------
# Domain models import these from here so they have a single authoritative
# location for the C-02 contract:
#   from app.core.tenancy import UUIDPrimaryKeyMixin, TenantMixin, ...
# or they can import directly from app.models.mixins (both work).

from app.models.mixins import (  # noqa: F401
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

__all__ = [
    "UUIDPrimaryKeyMixin",
    "TimestampMixin",
    "SoftDeleteMixin",
    "TenantMixin",
    "resolve_tenant",
]


# ---------------------------------------------------------------------------
# Base tenant resolver
# ---------------------------------------------------------------------------

async def resolve_tenant(
    tenant_id: uuid.UUID,
    session,  # AsyncSession — type hint omitted to avoid circular import
) -> uuid.UUID:
    """Validate that a tenant_id corresponds to an active tenant and return it.

    This is the base resolver for C-02. In C-03, this function will be called
    from the `get_tenant` FastAPI dependency after extracting the tenant_id from
    a verified JWT claim.

    Args:
        tenant_id: The tenant UUID extracted server-side (from JWT in C-03;
                   provided directly in C-02 tests). NEVER from a client parameter.
        session:   The current async database session.

    Returns:
        The tenant_id if the tenant exists and is active.

    Raises:
        ValueError: If the tenant does not exist or is inactive.

    Note:
        The `get_tenant` FastAPI dependency (in core/dependencies.py) is intentionally
        NOT implemented here — it requires JWT verification from C-03. This function
        handles only the validation-and-return contract for use once the tenant_id
        is already known.
    """
    from sqlalchemy import select
    from app.models.tenant import Tenant, TenantEstado

    stmt = select(Tenant).where(
        Tenant.id == tenant_id,
        Tenant.deleted_at.is_(None),
    )
    result = await session.execute(stmt)
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise ValueError(f"Tenant {tenant_id} not found or has been soft-deleted.")

    if tenant.estado != TenantEstado.activo:
        raise ValueError(
            f"Tenant {tenant_id} is not active (estado={tenant.estado}). "
            "Access denied."
        )

    return tenant_id
