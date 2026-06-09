"""
tests/test_database.py — Smoke tests for database connectivity.
TDD: RED (3.3) → GREEN (3.4) → TRIANGULATE (3.5)

These tests require a real PostgreSQL database (asyncpg does not support SQLite).
Set DATABASE_URL_TEST in the environment before running.
Tests are skipped automatically if DATABASE_URL_TEST is not set.
"""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession


class TestDatabaseConnection:
    """(GREEN 3.4) Smoke: async session executes SELECT 1 against test DB."""

    @pytest.mark.asyncio
    async def test_select_one_returns_result(self, db_session: AsyncSession):
        """A session async can execute a trivial query and get a result."""
        result = await db_session.execute(text("SELECT 1 AS value"))
        row = result.fetchone()
        assert row is not None
        assert row.value == 1

    @pytest.mark.asyncio
    async def test_session_is_open(self, db_session: AsyncSession):
        """Session is in a valid, open state after the fixture provides it."""
        assert db_session.is_active


class TestDatabaseSessionClosure:
    """(TRIANGULATE 3.5) Session closes correctly even after an exception."""

    @pytest.mark.asyncio
    async def test_session_closes_on_exception(self, test_engine):
        """Session must close without leaking a connection to the pool when
        an exception is raised inside the get_db dependency scope."""
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

        factory = async_sessionmaker(
            bind=test_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        session_closed = False

        async def simulate_get_db():
            """Simulate the get_db dependency behavior."""
            nonlocal session_closed
            async with factory() as session:
                try:
                    yield session
                except Exception:
                    await session.rollback()
                    raise
                finally:
                    await session.close()
                    session_closed = True

        gen = simulate_get_db()
        session = await gen.__anext__()

        # Simulate an error in the handler
        with pytest.raises(RuntimeError):
            await gen.athrow(RuntimeError("simulated handler error"))

        assert session_closed, "Session must be closed even after an exception"

    @pytest.mark.asyncio
    async def test_pool_not_exhausted_after_multiple_sessions(self, test_engine):
        """Creating and closing many sessions does not exhaust the connection pool."""
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

        factory = async_sessionmaker(
            bind=test_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        for _ in range(10):
            async with factory() as session:
                result = await session.execute(text("SELECT 1"))
                assert result.fetchone() is not None
