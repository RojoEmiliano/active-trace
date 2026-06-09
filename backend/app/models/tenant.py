"""
app/models/tenant.py — Tenant ORM model.

The Tenant is the root entity of multi-tenant isolation. Design D1 from design.md:
  - Every other domain table has a tenant_id FK pointing here.
  - tenants itself does NOT carry a tenant_id (it is the isolation root).
  - Inherits: UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin.
  - Does NOT inherit TenantMixin (D1).

Table: tenants
Columns (D1):
  id          UUID PK (v4, client-side default)
  slug        VARCHAR UNIQUE NOT NULL — URL-safe identifier for the institution
  nombre      VARCHAR NOT NULL       — human-readable name
  estado      ENUM (Activo|Inactivo) NOT NULL default Activo
  created_at  TIMESTAMPTZ NOT NULL
  updated_at  TIMESTAMPTZ NOT NULL
  deleted_at  TIMESTAMPTZ NULL
"""
import enum

from sqlalchemy import Enum, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


# ---------------------------------------------------------------------------
# Estado enum
# ---------------------------------------------------------------------------

class TenantEstado(str, enum.Enum):
    """Lifecycle state of a Tenant.

    - activo: tenant is active and can be used.
    - inactivo: tenant is deactivated (access suspended) but not deleted.

    State changes are performed by updating the estado column; the row is
    never physically deleted (soft-delete is the only deletion mechanism).
    """

    activo = "Activo"
    inactivo = "Inactivo"


# ---------------------------------------------------------------------------
# Tenant model
# ---------------------------------------------------------------------------

class Tenant(
    Base,
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Root entity for multi-tenant isolation.

    Every institution that uses activia-trace is represented as a Tenant.
    All domain entities (users, courses, grades, etc.) carry a tenant_id FK
    pointing to this table.

    Tenant itself does NOT carry a tenant_id — it is the isolation root (D1).
    """

    __tablename__ = "tenants"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_tenants_slug"),
        # NOTE: No tenant_id column — tenants is the isolation root (D1).
    )

    slug: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        unique=True,
        index=True,
        comment="URL-safe unique identifier for the institution (e.g. 'utn-buenos-aires')",
    )
    nombre: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Human-readable display name for the institution",
    )
    estado: Mapped[TenantEstado] = mapped_column(
        Enum(
            TenantEstado,
            name="tenant_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=TenantEstado.activo,
        server_default="Activo",
        comment="Lifecycle state: Activo (default) or Inactivo",
    )

    def __init__(self, **kwargs):
        """Ensure Python-side defaults are set at instantiation time.

        SQLAlchemy mapped_column default fires at INSERT (not __init__).
        This __init__ explicitly sets the Python default so estado is
        available before the first flush.
        """
        kwargs.setdefault("estado", TenantEstado.activo)
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<Tenant id={self.id} slug={self.slug!r} estado={self.estado}>"
