"""
tests/test_salario_repository.py — TDD tests para SalarioBaseRepository.get_vigente (C-18).

Strict TDD:
  6.1 RED: test_get_vigente_returns_base_for_period
      GREEN: implementar get_vigente
      TRIANGULATE: test_get_vigente_returns_none_outside_range,
                   test_get_vigente_abierta_vigencia
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


async def _drop_all_clean(conn) -> None:
    from app.core.database import Base
    import app.models  # noqa: F401

    await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
    result = await conn.execute(
        text(
            "SELECT typname FROM pg_type "
            "WHERE typcategory = 'E' "
            "AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')"
        )
    )
    for (typname,) in result.fetchall():
        await conn.execute(text(f'DROP TYPE IF EXISTS "{typname}" CASCADE'))


@pytest_asyncio.fixture(autouse=True)
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"sal-repo-{uuid.uuid4().hex[:8]}", nombre="Sal Test", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _make_base(session, tenant_id, rol, monto, desde, hasta=None):
    from app.models.liquidacion import SalarioBase
    sb = SalarioBase(
        tenant_id=tenant_id,
        rol=rol,
        monto=monto,
        desde=desde,
        hasta=hasta,
    )
    session.add(sb)
    await session.flush()
    return sb


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestGetVigente:
    """SalarioBaseRepository.get_vigente — RED → GREEN → TRIANGULATE."""

    @pytest.mark.asyncio
    async def test_get_vigente_returns_base_for_period(self, db_session, tenant):
        """RED test: get_vigente retorna el registro cuya vigencia cubre el período."""
        from app.repositories.salario_base_repo import SalarioBaseRepository

        await _make_base(db_session, tenant.id, "PROFESOR", 10000, date(2025, 1, 1))

        repo = SalarioBaseRepository(db_session, tenant.id)
        result = await repo.get_vigente("PROFESOR", "2025-07")

        assert result is not None
        assert result.rol == "PROFESOR"
        assert float(result.monto) == 10000

    @pytest.mark.asyncio
    async def test_get_vigente_returns_none_outside_range(self, db_session, tenant):
        """TRIANGULATE: retorna None cuando el período es anterior a desde."""
        from app.repositories.salario_base_repo import SalarioBaseRepository

        await _make_base(db_session, tenant.id, "PROFESOR", 10000, date(2025, 8, 1))

        repo = SalarioBaseRepository(db_session, tenant.id)
        result = await repo.get_vigente("PROFESOR", "2025-07")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_vigente_abierta_vigencia(self, db_session, tenant):
        """TRIANGULATE: hasta=None es abierto — cubre cualquier período posterior a desde."""
        from app.repositories.salario_base_repo import SalarioBaseRepository

        await _make_base(db_session, tenant.id, "TUTOR", 8000, date(2024, 1, 1), hasta=None)

        repo = SalarioBaseRepository(db_session, tenant.id)
        result = await repo.get_vigente("TUTOR", "2030-12")

        assert result is not None
        assert result.rol == "TUTOR"

    @pytest.mark.asyncio
    async def test_get_vigente_returns_none_despues_de_hasta(self, db_session, tenant):
        """TRIANGULATE: registro con hasta < período no es vigente."""
        from app.repositories.salario_base_repo import SalarioBaseRepository

        await _make_base(
            db_session, tenant.id, "NEXO", 9000,
            date(2024, 1, 1), hasta=date(2025, 6, 30)
        )

        repo = SalarioBaseRepository(db_session, tenant.id)
        result = await repo.get_vigente("NEXO", "2025-07")

        assert result is None
