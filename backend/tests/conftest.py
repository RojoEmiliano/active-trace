"""
tests/conftest.py — Shared pytest fixtures for activia-trace backend tests.

Database tests require a real PostgreSQL instance (asyncpg does not support SQLite).
Set DATABASE_URL_TEST in the environment or .env before running integration tests.

  Example:
    DATABASE_URL_TEST=postgresql+asyncpg://activia:changeme@localhost:5432/activia_trace_test
    pytest tests/

Fixtures:
  - settings          : a Settings instance with test overrides
  - test_engine       : async engine pointed at the test database
  - db_session        : async session scoped to each test function
  - app               : the FastAPI application instance
  - async_client      : httpx AsyncClient against the app (no real network)
"""
import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ---------------------------------------------------------------------------
# Test environment defaults — set before any Settings import.
# Values can be overridden by the actual environment or a .env file.
# These defaults are valid for the local Docker Compose stack.
# ---------------------------------------------------------------------------
_TEST_ENV_DEFAULTS = {
    "DATABASE_URL": "postgresql+asyncpg://activia:changeme@localhost:5432/activia_trace",
    "DATABASE_URL_TEST": "postgresql+asyncpg://activia:changeme@localhost:5432/activia_trace",
    "SECRET_KEY": "supersecretkeyforjwttokensatleast32charslong!",
    "ENCRYPTION_KEY": "encryptionkey32byteslong12345678",
}

for _key, _value in _TEST_ENV_DEFAULTS.items():
    os.environ.setdefault(_key, _value)


# ---------------------------------------------------------------------------
# Settings fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def settings():
    """Return a Settings instance loaded from environment / .env."""
    # Ensure required env vars are present before any test runs.
    # If they are missing the test collection itself will fail clearly.
    from app.core.config import Settings

    return Settings()


# ---------------------------------------------------------------------------
# Database fixtures (require DATABASE_URL_TEST)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def test_engine(settings):
    """Async engine pointed at the test database.

    Requires DATABASE_URL_TEST to be set.
    Skips the test if the variable is absent (no mocked DB).
    """
    db_url = settings.database_url_test
    if not db_url:
        pytest.skip(
            "DATABASE_URL_TEST not set — skipping database integration test. "
            "Set DATABASE_URL_TEST in the environment to run these tests."
        )

    engine = create_async_engine(db_url, echo=False, pool_pre_ping=True)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, Any]:
    """Async session for the test database, scoped to one test function.

    The session is NOT committed — each test runs in isolation.
    A manual rollback is performed at teardown to leave the DB clean.
    """
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# FastAPI application fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def app(settings):
    """Return the FastAPI application instance.

    Overrides the database URL with the test database so that the lifespan
    initialises the engine against the test DB.
    """
    # Set DATABASE_URL to the test URL so main.py lifespan uses it.
    test_url = settings.database_url_test or settings.database_url
    os.environ["DATABASE_URL"] = test_url

    from app.main import create_app

    return create_app()


@pytest_asyncio.fixture(scope="function")
async def async_client(app) -> AsyncGenerator[AsyncClient, Any]:
    """httpx AsyncClient against the FastAPI app with lifespan triggered.

    Uses ASGITransport with lifespan="auto" so that FastAPI's startup/shutdown
    events (engine initialisation) run before the first test request.
    """
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        # Manually trigger lifespan startup via the ASGI lifespan protocol
        # httpx AsyncClient does not trigger lifespan by default.
        # We use the app's router lifespan directly.
        async with app.router.lifespan_context(app):
            yield client
