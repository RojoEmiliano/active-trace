"""
tests/test_base_repository.py — TDD tests for BaseRepository tenant-scoped generic repository.

D3 from design.md:
  - Scope ON by default: every read filters by tenant_id AND deleted_at IS NULL
  - add() stamps tenant_id from context; cross-tenant write rejected
  - soft_delete() sets deleted_at, no physical DELETE
  - Tenant A never sees Tenant B data

Tasks 5.1–5.7: RED → GREEN → TRIANGULATE

Uses ephemeral test table with the full domain mixin composition.
"""
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.mixins import (
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.repositories.base import BaseRepository


# ---------------------------------------------------------------------------
# Ephemeral test models
# ---------------------------------------------------------------------------

class _RepoTestBase(DeclarativeBase):
    pass


class _RepoTenantTable(_RepoTestBase):
    """Stand-in tenants table for FK in the repo test models."""

    __tablename__ = "repo_test_tenants"
    __table_args__ = {"extend_existing": True}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True)


class _Item(
    _RepoTestBase,
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    SoftDeleteMixin,
):
    """Domain entity with tenant_id FK pointing to the ephemeral tenants table."""

    __tablename__ = "repo_test_items"
    __table_args__ = {"extend_existing": True}

    name: Mapped[str] = mapped_column(String(100))
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repo_test_tenants.id"),
        nullable=False,
        index=True,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _drop_repo_tables(conn):
    _RepoTestBase.metadata.drop_all(conn, checkfirst=True)


def _create_repo_tables(conn):
    _RepoTestBase.metadata.create_all(conn)


@pytest_asyncio.fixture
async def repo_tables(test_engine):
    """Create ephemeral repo test tables, then drop."""
    async with test_engine.begin() as conn:
        await conn.run_sync(_drop_repo_tables)
        await conn.run_sync(_create_repo_tables)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(_drop_repo_tables)


@pytest_asyncio.fixture
async def repo_session(test_engine, repo_tables):
    """AsyncSession for repo tests."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    Session = async_sessionmaker(
        bind=test_engine, expire_on_commit=False, autoflush=False
    )
    async with Session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def two_tenants(repo_session):
    """Seed two tenants in the repo_test_tenants table. Returns (tenant_a_id, tenant_b_id)."""
    tenant_a = _RepoTenantTable(id=uuid.uuid4(), slug="tenant-a")
    tenant_b = _RepoTenantTable(id=uuid.uuid4(), slug="tenant-b")
    repo_session.add_all([tenant_a, tenant_b])
    await repo_session.flush()
    return tenant_a.id, tenant_b.id


# ---------------------------------------------------------------------------
# Tests: Isolation — Tenant A never sees Tenant B data
# ---------------------------------------------------------------------------

class TestTenantIsolation:
    """5.1 / 5.4 — Repo with tenant A context only returns tenant A rows."""

    async def test_list_returns_only_own_tenant_rows(
        self, repo_session, two_tenants
    ):
        """5.1 RED→GREEN: list from tenant A returns only A rows."""
        tenant_a_id, tenant_b_id = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)
        repo_b = BaseRepository(_Item, repo_session, tenant_b_id)

        # Seed items for both tenants
        item_a = _Item(name="item-for-A")
        item_b = _Item(name="item-for-B")
        await repo_a.add(item_a)
        await repo_b.add(item_b)
        await repo_session.flush()

        items_a = await repo_a.list()
        items_b = await repo_b.list()

        assert len(items_a) == 1
        assert items_a[0].name == "item-for-A"
        assert len(items_b) == 1
        assert items_b[0].name == "item-for-B"

    async def test_get_by_id_of_b_from_a_returns_none(
        self, repo_session, two_tenants
    ):
        """5.4 TRIANGULATE: get_by_id of a B item from A context returns None."""
        tenant_a_id, tenant_b_id = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)
        repo_b = BaseRepository(_Item, repo_session, tenant_b_id)

        item_b = _Item(name="b-secret")
        await repo_b.add(item_b)
        await repo_session.flush()

        # Tenant A tries to read tenant B's item by its id
        result = await repo_a.get_by_id(item_b.id)
        assert result is None, "Tenant A must NEVER see Tenant B's rows"

    async def test_list_from_a_does_not_include_b_rows(
        self, repo_session, two_tenants
    ):
        """5.4 TRIANGULATE: list from A does not include any B rows."""
        tenant_a_id, tenant_b_id = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)
        repo_b = BaseRepository(_Item, repo_session, tenant_b_id)

        item_b1 = _Item(name="b-item-1")
        item_b2 = _Item(name="b-item-2")
        await repo_b.add(item_b1)
        await repo_b.add(item_b2)
        await repo_session.flush()

        items_a = await repo_a.list()
        assert len(items_a) == 0, "Tenant A list must return 0 items (no B rows)"


# ---------------------------------------------------------------------------
# Tests: add() stamps tenant_id from context
# ---------------------------------------------------------------------------

class TestAddStampsTenantId:
    """5.3 / 5.5 — add() sets tenant_id from repo context; cross-tenant write rejected."""

    async def test_add_stamps_tenant_id_from_context(
        self, repo_session, two_tenants
    ):
        """5.5 TRIANGULATE: add without explicit tenant_id stamps the context tenant."""
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="stamped-item")
        # item has no tenant_id set yet
        assert item.tenant_id is None or item.tenant_id == uuid.UUID(int=0)

        await repo_a.add(item)
        await repo_session.flush()

        assert item.tenant_id == tenant_a_id

    async def test_add_with_wrong_tenant_id_raises(
        self, repo_session, two_tenants
    ):
        """5.5 TRIANGULATE: add with tenant_id of B in context A raises and doesn't persist."""
        tenant_a_id, tenant_b_id = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="cross-tenant-attempt")
        item.tenant_id = tenant_b_id  # Wrong tenant

        with pytest.raises(ValueError, match="cross.tenant"):
            await repo_a.add(item)

        # Verify nothing was persisted
        await repo_session.flush()
        items_a = await repo_a.list()
        assert all(i.name != "cross-tenant-attempt" for i in items_a)


# ---------------------------------------------------------------------------
# Tests: Soft delete
# ---------------------------------------------------------------------------

class TestSoftDelete:
    """5.6 TRIANGULATE — soft_delete sets deleted_at; row not physically deleted."""

    async def test_soft_delete_sets_deleted_at(self, repo_session, two_tenants):
        """soft_delete sets deleted_at to a non-null timestamp."""
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="to-be-deleted")
        await repo_a.add(item)
        await repo_session.flush()
        item_id = item.id

        await repo_a.soft_delete(item_id)
        await repo_session.flush()

        # Load directly by id from session to see deleted_at
        reloaded = await repo_session.get(_Item, item_id)
        assert reloaded is not None
        assert reloaded.deleted_at is not None

    async def test_soft_deleted_row_excluded_from_default_reads(
        self, repo_session, two_tenants
    ):
        """5.6 TRIANGULATE: list and get_by_id exclude soft-deleted rows."""
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="deleted-item")
        await repo_a.add(item)
        await repo_session.flush()
        item_id = item.id

        await repo_a.soft_delete(item_id)
        await repo_session.flush()

        # list should not include the deleted item
        items = await repo_a.list()
        assert all(i.id != item_id for i in items), "Deleted items must not appear in list"

        # get_by_id should return None for deleted item
        result = await repo_a.get_by_id(item_id)
        assert result is None, "get_by_id must return None for soft-deleted rows"

    async def test_soft_deleted_row_exists_physically(
        self, test_engine, repo_session, repo_tables, two_tenants
    ):
        """5.6 TRIANGULATE: raw query finds the row with deleted_at set (no physical DELETE)."""
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="physically-present")
        await repo_a.add(item)
        await repo_session.flush()
        item_id = item.id

        await repo_a.soft_delete(item_id)
        await repo_session.commit()

        async with test_engine.connect() as conn:
            result = await conn.execute(
                text(
                    "SELECT deleted_at FROM repo_test_items WHERE id = :id"
                ),
                {"id": str(item_id)},
            )
            row = result.fetchone()
            assert row is not None, "Row must still exist physically after soft delete"
            assert row[0] is not None, "deleted_at must be set"


# ---------------------------------------------------------------------------
# Tests: exists()
# ---------------------------------------------------------------------------

class TestExists:
    """exists() is tenant-scoped."""

    async def test_exists_true_for_own_tenant(self, repo_session, two_tenants):
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="exists-check")
        await repo_a.add(item)
        await repo_session.flush()

        assert await repo_a.exists(item.id) is True

    async def test_exists_false_for_other_tenant(self, repo_session, two_tenants):
        tenant_a_id, tenant_b_id = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)
        repo_b = BaseRepository(_Item, repo_session, tenant_b_id)

        item_b = _Item(name="b-only-item")
        await repo_b.add(item_b)
        await repo_session.flush()

        # A cannot see B's item
        assert await repo_a.exists(item_b.id) is False

    async def test_exists_false_for_deleted(self, repo_session, two_tenants):
        tenant_a_id, _ = two_tenants
        repo_a = BaseRepository(_Item, repo_session, tenant_a_id)

        item = _Item(name="deleted-for-exists")
        await repo_a.add(item)
        await repo_session.flush()
        await repo_a.soft_delete(item.id)
        await repo_session.flush()

        assert await repo_a.exists(item.id) is False
