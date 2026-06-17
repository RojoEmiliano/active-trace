"""
alembic/env.py — Alembic environment configuration for async engine (asyncpg).

Key design decisions:
  1. Uses asyncpg driver via SQLAlchemy 2.0 async engine.
  2. Reads DATABASE_URL from Settings (pydantic-settings) — not from alembic.ini.
  3. Applies asyncio.WindowsSelectorEventLoopPolicy() on Windows/Python 3.13
     to avoid "RuntimeError: Event loop is closed" with asyncpg.
  4. Imports app.core.database.Base so Alembic auto-detects model metadata.
  5. No domain migrations in C-01 — first migration (001_tenant) is in C-02.

Running migrations:
    cd backend
    alembic upgrade heads      # apply all migrations (plural: this repo has a forked chain)
    alembic revision --autogenerate -m "add_tenant"   # generate new migration
"""
import asyncio
import sys
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# ---------------------------------------------------------------------------
# Alembic Config object — gives access to values in alembic.ini
# ---------------------------------------------------------------------------
config = context.config

# Interpret the config file for Python logging if present
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---------------------------------------------------------------------------
# Import the declarative Base so Alembic can discover model metadata.
# Models registered on Base.metadata will be included in --autogenerate diffs.
# ---------------------------------------------------------------------------
from app.core.database import Base  # noqa: E402
import app.models  # noqa: E402 — registers all models on Base.metadata for autogenerate

target_metadata = Base.metadata

# ---------------------------------------------------------------------------
# Override DATABASE_URL from the application Settings (not from alembic.ini)
# ---------------------------------------------------------------------------


def get_database_url() -> str:
    """Read DATABASE_URL from environment / .env via pydantic-settings."""
    try:
        from app.core.config import get_settings

        return get_settings().database_url
    except Exception:
        # Fallback to alembic.ini value if Settings cannot be loaded
        url = config.get_main_option("sqlalchemy.url")
        if not url:
            raise RuntimeError(
                "Cannot determine DATABASE_URL. "
                "Set DATABASE_URL in the environment or in alembic.ini."
            )
        return url


# ---------------------------------------------------------------------------
# Offline migrations (generate SQL without connecting to DB)
# ---------------------------------------------------------------------------


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Configures the context with a URL only (no engine connection).
    Generates the SQL script without connecting to the database.
    """
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# ---------------------------------------------------------------------------
# Online migrations (apply directly to database via async connection)
# ---------------------------------------------------------------------------


def do_run_migrations(connection: Connection) -> None:
    """Run migrations using a synchronous connection (wrapped by asyncio runner)."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations."""
    url = get_database_url()

    # Build a connectable from the config, overriding the URL
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = url

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # NullPool: no connection reuse during migrations
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the async runner.

    Applies the Windows event loop policy fix for asyncpg on Python 3.13.
    """
    # GOTCHA (Windows + asyncpg + Python 3.13):
    # asyncpg requires the SelectorEventLoop on Windows. Without this policy,
    # Alembic's asyncio.run() fails with "RuntimeError: Event loop is closed".
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(run_async_migrations())


# ---------------------------------------------------------------------------
# Entry point — Alembic calls this module directly
# ---------------------------------------------------------------------------

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
