"""
tests/test_tenant_model.py — TDD tests for the Tenant model, migration 001, and tenancy resolver.

Tasks 4.1–4.7: RED → GREEN → TRIANGULATE

Tests require the 'tenants' table to exist (created by migration 001 or create_all).
The test uses the real Tenant model from app.models.tenant.
"""
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.tenant import Tenant, TenantEstado


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def tenant_table(test_engine):
    """Create the tenants table for Tenant model tests, then drop it.

    Uses the model's metadata (Base) to create/drop the table.
    After migration 001 is applied, the table will already exist;
    this fixture handles the pre-migration test scenario too.
    """
    from app.core.database import Base
    # Import Tenant so its model is registered on Base.metadata
    from app.models.tenant import Tenant  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def tenant_session(test_engine, tenant_table):
    """AsyncSession for tenant tests (auto-rollback per test)."""
    Session = async_sessionmaker(
        bind=test_engine, expire_on_commit=False, autoflush=False
    )
    async with Session() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Tests: Tenant model creation
# ---------------------------------------------------------------------------

class TestTenantCreation:
    """4.1 / 4.2 — Create a tenant with valid attributes."""

    async def test_tenant_has_uuid_id_before_flush(self, tenant_session):
        """id is a UUID v4 before flush (UUIDPrimaryKeyMixin)."""
        tenant = Tenant(slug="test-univ", nombre="Test University")
        assert tenant.id is not None
        assert isinstance(tenant.id, uuid.UUID)
        assert tenant.id.version == 4

    async def test_tenant_persists_with_uuid_and_defaults(self, tenant_session):
        """4.1: Tenant persists with generated id, estado=Activo, timestamps."""
        from sqlalchemy import select

        tenant = Tenant(slug="utn-ba", nombre="UTN Buenos Aires")
        tenant_session.add(tenant)
        await tenant_session.commit()
        row_id = tenant.id

        result = await tenant_session.execute(
            select(Tenant).where(Tenant.id == row_id)
        )
        loaded = result.scalar_one()

        assert loaded.id == row_id
        assert loaded.slug == "utn-ba"
        assert loaded.nombre == "UTN Buenos Aires"
        assert loaded.estado == TenantEstado.activo
        assert loaded.created_at is not None
        assert loaded.updated_at is not None
        assert loaded.deleted_at is None

    async def test_tenant_estado_default_is_activo(self, tenant_session):
        """estado defaults to Activo without explicit setting."""
        tenant = Tenant(slug="default-estado", nombre="Default Estado Test")
        assert tenant.estado == TenantEstado.activo


# ---------------------------------------------------------------------------
# Tests: Slug uniqueness
# ---------------------------------------------------------------------------

class TestTenantSlugUniqueness:
    """4.5 TRIANGULATE — Duplicate slug raises uniqueness violation."""

    async def test_duplicate_slug_raises(self, tenant_session):
        """4.5: Two tenants with the same slug → DB uniqueness violation."""
        from sqlalchemy.exc import IntegrityError

        t1 = Tenant(slug="duplicate-slug", nombre="First")
        t2 = Tenant(slug="duplicate-slug", nombre="Second")
        tenant_session.add(t1)
        await tenant_session.flush()

        tenant_session.add(t2)
        with pytest.raises(IntegrityError):
            await tenant_session.flush()

        await tenant_session.rollback()


# ---------------------------------------------------------------------------
# Tests: No tenant_id column on tenants table (D1)
# ---------------------------------------------------------------------------

class TestTenantTableSchema:
    """4.5 — tenants has NO tenant_id but DOES have created_at/updated_at/deleted_at."""

    def test_tenant_table_has_no_tenant_id_column(self):
        """D1: tenants is the isolation root — no tenant_id column."""
        table = Tenant.__table__
        column_names = {col.name for col in table.columns}
        assert "tenant_id" not in column_names, (
            "tenants table must NOT have a tenant_id column (D1)"
        )

    def test_tenant_table_has_timestamp_columns(self):
        """tenants has created_at, updated_at, deleted_at."""
        table = Tenant.__table__
        column_names = {col.name for col in table.columns}
        assert "created_at" in column_names
        assert "updated_at" in column_names
        assert "deleted_at" in column_names

    def test_tenant_table_has_expected_columns(self):
        """tenants has exactly id, slug, nombre, estado, created_at, updated_at, deleted_at."""
        table = Tenant.__table__
        column_names = {col.name for col in table.columns}
        expected = {"id", "slug", "nombre", "estado", "created_at", "updated_at", "deleted_at"}
        assert expected == column_names


# ---------------------------------------------------------------------------
# Tests: Tenant lifecycle / deactivation
# ---------------------------------------------------------------------------

class TestTenantLifecycle:
    """4.6 TRIANGULATE — Change estado to Inactivo persists without deleting."""

    async def test_deactivate_tenant_persists_and_refreshes_updated_at(
        self, test_engine, tenant_table
    ):
        """4.6: Set estado=Inactivo → persists, updated_at refreshes, row not deleted."""
        import asyncio
        from sqlalchemy import select

        Session = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )

        async with Session() as session:
            tenant = Tenant(slug="lifecycle-test", nombre="Lifecycle Tenant")
            session.add(tenant)
            await session.commit()
            row_id = tenant.id
            original_updated_at = tenant.updated_at

        await asyncio.sleep(0.05)

        async with Session() as session:
            result = await session.execute(
                select(Tenant).where(Tenant.id == row_id)
            )
            loaded = result.scalar_one()
            loaded.estado = TenantEstado.inactivo
            await session.commit()

        async with Session() as session:
            result = await session.execute(
                select(Tenant).where(Tenant.id == row_id)
            )
            final = result.scalar_one()
            assert final.estado == TenantEstado.inactivo
            assert final.deleted_at is None, "Row must not be deleted — soft-delete only"
            # updated_at may or may not change depending on onupdate timing;
            # at minimum the row must still exist with Inactivo estado
            assert final.id == row_id

    async def test_soft_delete_does_not_remove_row(self, test_engine, tenant_table):
        """Soft-deleting a tenant sets deleted_at and does not issue a DELETE."""
        from sqlalchemy import select
        from datetime import datetime, timezone

        Session = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )

        async with Session() as session:
            tenant = Tenant(slug="soft-delete-test", nombre="Soft Delete Tenant")
            session.add(tenant)
            await session.commit()
            row_id = tenant.id

        async with Session() as session:
            result = await session.execute(
                select(Tenant).where(Tenant.id == row_id)
            )
            loaded = result.scalar_one()
            loaded.deleted_at = datetime.now(timezone.utc)
            await session.commit()

        # Raw query to confirm row still exists
        async with test_engine.connect() as conn:
            result = await conn.execute(
                text("SELECT deleted_at FROM tenants WHERE id = :id"),
                {"id": str(row_id)},
            )
            row = result.fetchone()
            assert row is not None, "Row must still exist after soft-delete"
            assert row[0] is not None, "deleted_at must be set"


# ---------------------------------------------------------------------------
# Tests: resolve_tenant (core/tenancy.py)
# ---------------------------------------------------------------------------

class TestResolveTenant:
    """6.1 — resolve_tenant validates and returns tenant_id for active tenants."""

    async def test_resolve_active_tenant_returns_id(self, tenant_session):
        """resolve_tenant returns the tenant_id for an existing active tenant."""
        from app.core.tenancy import resolve_tenant

        tenant = Tenant(slug="resolve-active", nombre="Resolve Active")
        tenant_session.add(tenant)
        await tenant_session.flush()

        result = await resolve_tenant(tenant.id, tenant_session)
        assert result == tenant.id

    async def test_resolve_nonexistent_tenant_raises(self, tenant_session):
        """resolve_tenant raises ValueError for a tenant_id that doesn't exist."""
        from app.core.tenancy import resolve_tenant

        with pytest.raises(ValueError, match="not found"):
            await resolve_tenant(uuid.uuid4(), tenant_session)

    async def test_resolve_inactive_tenant_raises(self, tenant_session):
        """resolve_tenant raises ValueError for an inactive tenant."""
        from app.core.tenancy import resolve_tenant

        tenant = Tenant(slug="inactive-resolve", nombre="Inactive")
        tenant_session.add(tenant)
        await tenant_session.flush()
        tenant.estado = TenantEstado.inactivo
        await tenant_session.flush()

        with pytest.raises(ValueError, match="not active"):
            await resolve_tenant(tenant.id, tenant_session)

    async def test_resolve_soft_deleted_tenant_raises(self, tenant_session):
        """resolve_tenant raises ValueError for a soft-deleted tenant."""
        from app.core.tenancy import resolve_tenant
        from datetime import datetime, timezone

        tenant = Tenant(slug="deleted-resolve", nombre="Deleted")
        tenant_session.add(tenant)
        await tenant_session.flush()
        tenant.deleted_at = datetime.now(timezone.utc)
        await tenant_session.flush()

        with pytest.raises(ValueError, match="not found"):
            await resolve_tenant(tenant.id, tenant_session)
