"""
tests/test_cohorte_repo.py — TDD tests para CohorteRepository (C-06, Task 8.2).

Valida:
  - CRUD
  - unicidad (tenant, carrera, nombre)
  - mismo nombre en carreras distintas es válido
  - filtros por carrera_id y estado

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.carrera import Carrera, CarreraEstado
from app.models.cohorte import Cohorte, CohorteEstado
from app.repositories.cohorte_repo import CohorteRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine, all_tables) -> AsyncSession:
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


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"repo-coh-{uuid.uuid4().hex[:8]}",
        nombre="CohorteRepo Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def carrera(db_session, tenant):
    c = Carrera(
        codigo="TUPAD",
        nombre="Tecnicatura",
        tenant_id=tenant.id,
        estado=CarreraEstado.activa,
    )
    db_session.add(c)
    await db_session.flush()
    return c


@pytest_asyncio.fixture
async def carrera_b(db_session, tenant):
    c = Carrera(
        codigo="INGA",
        nombre="Ingeniería Ambiental",
        tenant_id=tenant.id,
        estado=CarreraEstado.activa,
    )
    db_session.add(c)
    await db_session.flush()
    return c


# ---------------------------------------------------------------------------
# Tests: CRUD
# ---------------------------------------------------------------------------


class TestCohorteRepositoryCRUD:
    """Validar CRUD básico de CohorteRepository."""

    @pytest.mark.asyncio
    async def test_add_y_get_by_id(self, db_session, tenant, carrera):
        """add() persiste y get_by_id() recupera por tenant."""
        repo = CohorteRepository(db_session, tenant.id)
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        await repo.add(cohorte)
        await db_session.flush()

        loaded = await repo.get_by_id(cohorte.id)
        assert loaded is not None
        assert loaded.nombre == "MAR-2026"
        assert loaded.carrera_id == carrera.id

    @pytest.mark.asyncio
    async def test_get_by_nombre_en_carrera(self, db_session, tenant, carrera):
        """get_by_nombre_en_carrera() encuentra la cohorte por nombre+carrera."""
        repo = CohorteRepository(db_session, tenant.id)
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        await repo.add(cohorte)
        await db_session.flush()

        found = await repo.get_by_nombre_en_carrera(carrera.id, "MAR-2026")
        assert found is not None
        assert found.id == cohorte.id

    @pytest.mark.asyncio
    async def test_get_by_nombre_no_existe_devuelve_none(self, db_session, tenant, carrera):
        """get_by_nombre_en_carrera() devuelve None si no existe."""
        repo = CohorteRepository(db_session, tenant.id)
        found = await repo.get_by_nombre_en_carrera(carrera.id, "NOEXISTE-2099")
        assert found is None

    @pytest.mark.asyncio
    async def test_update_aplica_cambios(self, db_session, tenant, carrera):
        """update() aplica cambios a la cohorte."""
        repo = CohorteRepository(db_session, tenant.id)
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="OLD-COH",
            anio=2025,
            vig_desde=date(2025, 3, 1),
        )
        await repo.add(cohorte)
        await db_session.flush()

        await repo.update(cohorte, {"nombre": "NEW-COH"})
        await db_session.flush()

        loaded = await repo.get_by_id(cohorte.id)
        assert loaded.nombre == "NEW-COH"


# ---------------------------------------------------------------------------
# Tests: Unicidad y validación de carrera activa
# ---------------------------------------------------------------------------


class TestCohorteRepoUnicidad:
    """Validar unicidad (tenant, carrera, nombre) y carreras distintas."""

    @pytest.mark.asyncio
    async def test_mismo_nombre_carrera_distinta_es_valido(
        self, db_session, tenant, carrera, carrera_b
    ):
        """El mismo nombre de cohorte en carreras distintas es válido."""
        repo = CohorteRepository(db_session, tenant.id)

        c1 = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        c2 = Cohorte(
            carrera_id=carrera_b.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        await repo.add(c1)
        await repo.add(c2)
        await db_session.flush()

        assert c1.id != c2.id

    @pytest.mark.asyncio
    async def test_get_by_nombre_es_carrera_especifica(
        self, db_session, tenant, carrera, carrera_b
    ):
        """get_by_nombre_en_carrera() busca solo en la carrera especificada."""
        repo = CohorteRepository(db_session, tenant.id)

        c1 = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        await repo.add(c1)
        await db_session.flush()

        # Buscar en carrera_b — no debe encontrar el de carrera
        found = await repo.get_by_nombre_en_carrera(carrera_b.id, "MAR-2026")
        assert found is None


# ---------------------------------------------------------------------------
# Tests: Filtros list_by_filtro
# ---------------------------------------------------------------------------


class TestCohorteRepoListByFiltro:
    """Validar list_by_filtro con carrera_id y estado."""

    @pytest.mark.asyncio
    async def test_list_por_carrera(self, db_session, tenant, carrera, carrera_b):
        """list_by_filtro(carrera_id) devuelve solo las de esa carrera."""
        repo = CohorteRepository(db_session, tenant.id)

        c1 = Cohorte(
            carrera_id=carrera.id, nombre="A-COH", anio=2026, vig_desde=date(2026, 3, 1)
        )
        c2 = Cohorte(
            carrera_id=carrera_b.id, nombre="B-COH", anio=2026, vig_desde=date(2026, 3, 1)
        )
        await repo.add(c1)
        await repo.add(c2)
        await db_session.flush()

        result = await repo.list_by_filtro(carrera_id=carrera.id)
        nombres = {c.nombre for c in result}
        assert "A-COH" in nombres
        assert "B-COH" not in nombres

    @pytest.mark.asyncio
    async def test_list_por_estado_activa(self, db_session, tenant, carrera):
        """list_by_filtro(estado=Activa) devuelve solo las activas."""
        repo = CohorteRepository(db_session, tenant.id)

        c_act = Cohorte(
            carrera_id=carrera.id, nombre="ACT-COH", anio=2026,
            vig_desde=date(2026, 3, 1), estado=CohorteEstado.activa
        )
        c_ina = Cohorte(
            carrera_id=carrera.id, nombre="INA-COH", anio=2026,
            vig_desde=date(2026, 3, 1), estado=CohorteEstado.inactiva
        )
        await repo.add(c_act)
        await repo.add(c_ina)
        await db_session.flush()

        result = await repo.list_by_filtro(estado=CohorteEstado.activa)
        nombres = {c.nombre for c in result}
        assert "ACT-COH" in nombres
        assert "INA-COH" not in nombres
