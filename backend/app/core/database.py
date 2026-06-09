"""
core/database.py — Async SQLAlchemy 2.0 engine, session factory and declarative Base.

Pattern: one engine per application process, one session per request (via dependency injection).
Engine is created at startup (via lifespan) and disposed at shutdown.

Driver: asyncpg (PostgreSQL only — no SQLite fallback, multi-tenant design requires PG features).
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models.

    All domain models inherit from this base. The Base is declared here so
    that alembic/env.py can import it and discover models via metadata.
    """

    pass


# Module-level references — populated by init_engine() during app lifespan.
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def init_engine(database_url: str) -> AsyncEngine:
    """Create the async engine and session factory.

    Call once during application startup (lifespan).
    Returns the engine so callers can await engine.dispose() on shutdown.
    """
    global _engine, _session_factory

    _engine = create_async_engine(
        database_url,
        echo=False,          # set to True for SQL debug logging
        pool_pre_ping=True,  # verify connections before use (handles stale connections)
        pool_size=10,
        max_overflow=20,
    )
    _session_factory = async_sessionmaker(
        bind=_engine,
        class_=AsyncSession,
        expire_on_commit=False,  # objects remain usable after commit (async pattern)
        autoflush=False,
        autocommit=False,
    )
    return _engine


def get_engine() -> AsyncEngine:
    """Return the module-level engine. Raises RuntimeError if not initialised."""
    if _engine is None:
        raise RuntimeError(
            "Database engine not initialised. Call init_engine() during app lifespan."
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the module-level session factory. Raises RuntimeError if not initialised."""
    if _session_factory is None:
        raise RuntimeError(
            "Session factory not initialised. Call init_engine() during app lifespan."
        )
    return _session_factory


async def dispose_engine() -> None:
    """Dispose the engine and release all connections.

    Call during application shutdown (lifespan finally block).
    """
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: async-generator that yields one session per request.

    Opens a session, yields it, and closes it in the finally block — guaranteeing
    cleanup even if the handler raises an exception (no connection leak to the pool).

    Usage:
        @router.get("/example")
        async def example(db: AsyncSession = Depends(get_db)):
            ...
    """
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
