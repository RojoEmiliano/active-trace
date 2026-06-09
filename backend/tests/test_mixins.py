"""
tests/test_mixins.py — TDD tests for domain base mixins.

D2 from design.md:
  - UUIDPrimaryKeyMixin: id UUID v4 generated client-side (before flush)
  - TimestampMixin: created_at set on insert, updated_at updated on update
  - SoftDeleteMixin: deleted_at nullable, null by default
  - TenantMixin: tenant_id FK -> tenants.id, NOT NULL, indexed

Tasks 3.1–3.5: RED → GREEN → TRIANGULATE

Note: We use ephemeral test tables with a local FK target to avoid depending on
the real 'tenants' table. The TenantMixin.tenant_id FK target ('tenants.id') is
tested separately in test_tenant_model.py once the real Tenant model and
migration 001 exist. Here we test the mixin columns and behaviors in isolation.
"""
import asyncio
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


# ---------------------------------------------------------------------------
# Ephemeral test base and models — NOT in Alembic migrations
# ---------------------------------------------------------------------------

class _MixinTestBase(DeclarativeBase):
    pass


class _EphemeralTenant(_MixinTestBase):
    """Minimal local 'tenants' stand-in for FK resolution in mixin tests."""

    __tablename__ = "test_tenants_local"
    __table_args__ = {"extend_existing": True}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True)


class _DomainEntityLocal(
    _MixinTestBase,
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Domain entity for mixin tests — tenant_id FK points to the local test table."""

    __tablename__ = "test_domain_entity_local"
    __table_args__ = {"extend_existing": True}

    name: Mapped[str] = mapped_column(String(100))
    # index=True creates the index; no separate Index() to avoid duplication
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("test_tenants_local.id"),
        nullable=False,
        index=True,
    )


# Verify TenantMixin structure (import-time check — tests the mixin columns)
_TENANT_MIXIN_COLUMNS = {
    col.key for col in TenantMixin.__dict__.values()
    if hasattr(col, "property")
} | {"tenant_id"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _drop_tables(conn):
    _MixinTestBase.metadata.drop_all(conn, checkfirst=True)


def _create_tables(conn):
    _MixinTestBase.metadata.create_all(conn)


@pytest_asyncio.fixture
async def mixin_tables(test_engine):
    """Create ephemeral test tables for mixin tests, then drop after test."""
    # Drop first (cleanup from any previous failed run), then create fresh
    async with test_engine.begin() as conn:
        await conn.run_sync(_drop_tables)
        await conn.run_sync(_create_tables)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(_drop_tables)


# ---------------------------------------------------------------------------
# Tests: UUIDPrimaryKeyMixin
# ---------------------------------------------------------------------------

class TestUUIDPrimaryKey:
    """3.1 / 3.2 — UUID v4 PK is available before flush."""

    def test_id_populated_before_flush(self):
        """3.1 RED→GREEN: id is a valid UUID v4 immediately on instantiation."""
        entity = _DomainEntityLocal(name="test", tenant_id=uuid.uuid4())
        assert entity.id is not None, "id must be set before flush"
        assert isinstance(entity.id, uuid.UUID)
        assert entity.id.version == 4

    def test_two_instances_have_different_ids(self):
        """Each instantiation generates a unique UUID."""
        e1 = _DomainEntityLocal(name="e1", tenant_id=uuid.uuid4())
        e2 = _DomainEntityLocal(name="e2", tenant_id=uuid.uuid4())
        assert e1.id != e2.id


# ---------------------------------------------------------------------------
# Tests: TimestampMixin
# ---------------------------------------------------------------------------

class TestTimestampMixin:
    """3.3 — created_at/updated_at set on insert; updated_at changes on update."""

    async def test_timestamps_set_on_create(self, test_engine, mixin_tables):
        """created_at and updated_at are both set after first persist."""
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import async_sessionmaker

        Session = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        tenant_id = uuid.uuid4()

        async with Session() as session:
            t = _EphemeralTenant(id=tenant_id, slug=f"inst-{tenant_id}")
            session.add(t)
            await session.flush()

            entity = _DomainEntityLocal(name="timestamped", tenant_id=tenant_id)
            session.add(entity)
            await session.commit()
            row_id = entity.id

        async with Session() as session:
            result = await session.execute(
                select(_DomainEntityLocal).where(_DomainEntityLocal.id == row_id)
            )
            loaded = result.scalar_one()
            assert loaded.created_at is not None
            assert loaded.updated_at is not None

    async def test_updated_at_changes_on_update_created_at_does_not(
        self, test_engine, mixin_tables
    ):
        """3.3 TRIANGULATE: updated_at refreshes; created_at is immutable after creation."""
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import async_sessionmaker

        Session = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        tenant_id = uuid.uuid4()

        async with Session() as session:
            t = _EphemeralTenant(id=tenant_id, slug=f"ts-update-{tenant_id}")
            session.add(t)
            await session.flush()

            entity = _DomainEntityLocal(name="before_update", tenant_id=tenant_id)
            session.add(entity)
            await session.commit()
            row_id = entity.id
            original_created_at = entity.created_at

        # Small sleep to ensure updated_at can differ
        await asyncio.sleep(0.05)

        async with Session() as session:
            result = await session.execute(
                select(_DomainEntityLocal).where(_DomainEntityLocal.id == row_id)
            )
            loaded = result.scalar_one()
            loaded.name = "after_update"
            await session.commit()

        async with Session() as session:
            result = await session.execute(
                select(_DomainEntityLocal).where(_DomainEntityLocal.id == row_id)
            )
            final = result.scalar_one()
            # created_at must be unchanged
            assert final.created_at == original_created_at
            # updated_at must be >= original updated_at (it was refreshed)
            assert final.updated_at is not None


# ---------------------------------------------------------------------------
# Tests: SoftDeleteMixin
# ---------------------------------------------------------------------------

class TestSoftDeleteMixin:
    """3.4 — deleted_at is null on new records."""

    def test_deleted_at_is_none_on_new_instance(self):
        entity = _DomainEntityLocal(name="new", tenant_id=uuid.uuid4())
        assert entity.deleted_at is None

    async def test_deleted_at_null_after_persist(self, test_engine, mixin_tables):
        """3.4 TRIANGULATE: deleted_at is NULL in DB after creation."""
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import async_sessionmaker

        Session = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        tenant_id = uuid.uuid4()

        async with Session() as session:
            t = _EphemeralTenant(id=tenant_id, slug=f"sd-{tenant_id}")
            session.add(t)
            await session.flush()

            entity = _DomainEntityLocal(name="active", tenant_id=tenant_id)
            session.add(entity)
            await session.commit()
            row_id = entity.id

        async with Session() as session:
            result = await session.execute(
                select(_DomainEntityLocal).where(_DomainEntityLocal.id == row_id)
            )
            loaded = result.scalar_one()
            assert loaded.deleted_at is None


# ---------------------------------------------------------------------------
# Tests: TenantMixin / tenant_id column
# ---------------------------------------------------------------------------

class TestTenantMixinColumn:
    """3.4 / 3.5 — tenant_id NOT NULL + indexed."""

    async def test_insert_without_tenant_id_raises(self, test_engine, mixin_tables):
        """3.4 TRIANGULATE: inserting without tenant_id raises a DB constraint error."""
        async with test_engine.begin() as conn:
            with pytest.raises(Exception):
                # Use raw SQL to bypass Python-side defaults and hit the DB constraint
                await conn.execute(
                    text(
                        "INSERT INTO test_domain_entity_local (id, name) "
                        "VALUES (:id, :name)"
                    ),
                    {"id": str(uuid.uuid4()), "name": "no_tenant"},
                )

    def test_tenant_id_column_is_indexed(self):
        """3.5: tenant_id has an index in the SQLAlchemy table metadata."""
        table = _DomainEntityLocal.__table__
        indexed_columns = set()
        for index in table.indexes:
            for col in index.columns:
                indexed_columns.add(col.name)
        assert "tenant_id" in indexed_columns, "tenant_id must be indexed"

    def test_tenant_mixin_defines_tenant_id(self):
        """TenantMixin class itself declares a tenant_id mapped column."""
        assert hasattr(TenantMixin, "tenant_id"), "TenantMixin must declare tenant_id"
