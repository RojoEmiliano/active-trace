"""
tests/test_carrera_repo.py — TDD tests para CarreraRepository (C-06, Task 8.1).

Valida:
  - CRUD completo
  - unicidad por tenant (mismo código en distintos tenants es válido)
  - lista filtrada por estado
  - aislamiento de tenant

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.carrera import Carrera, CarreraEstado
from app.repositories.carrera_repo import CarreraRepository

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
        slug=f"repo-carr-{uuid.uuid4().hex[:8]}",
        nombre="CarreraRepo Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"repo-carr-b-{uuid.uuid4().hex[:8]}",
        nombre="CarreraRepo Test Tenant B",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Tests: CRUD
# ---------------------------------------------------------------------------


class TestCarreraRepositoryCRUD:
    """Validar CRUD básico de CarreraRepository."""

    @pytest.mark.asyncio
    async def test_add_y_get_by_id(self, db_session, tenant):
        """add() persiste la carrera y get_by_id() la recupera por tenant."""
        repo = CarreraRepository(db_session, tenant.id)
        carrera = Carrera(codigo="TUPAD", nombre="Tecnicatura en Programación")
        await repo.add(carrera)
        await db_session.flush()

        loaded = await repo.get_by_id(carrera.id)
        assert loaded is not None
        assert loaded.codigo == "TUPAD"
        assert loaded.tenant_id == tenant.id

    @pytest.mark.asyncio
    async def test_get_by_id_otro_tenant_devuelve_none(self, db_session, tenant, tenant_b):
        """get_by_id() no devuelve entidades de otro tenant."""
        repo_a = CarreraRepository(db_session, tenant.id)
        repo_b = CarreraRepository(db_session, tenant_b.id)

        carrera = Carrera(codigo="AISLA", nombre="Aislamiento")
        await repo_a.add(carrera)
        await db_session.flush()

        result = await repo_b.get_by_id(carrera.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_codigo(self, db_session, tenant):
        """get_by_codigo() encuentra por código dentro del tenant."""
        repo = CarreraRepository(db_session, tenant.id)
        carrera = Carrera(codigo="PROG", nombre="Programación")
        await repo.add(carrera)
        await db_session.flush()

        found = await repo.get_by_codigo("PROG")
        assert found is not None
        assert found.id == carrera.id

    @pytest.mark.asyncio
    async def test_get_by_codigo_no_existe_devuelve_none(self, db_session, tenant):
        """get_by_codigo() devuelve None para un código inexistente."""
        repo = CarreraRepository(db_session, tenant.id)
        found = await repo.get_by_codigo("NOEXISTE")
        assert found is None

    @pytest.mark.asyncio
    async def test_update_aplica_cambios(self, db_session, tenant):
        """update() aplica los cambios a la entidad."""
        repo = CarreraRepository(db_session, tenant.id)
        carrera = Carrera(codigo="OLD", nombre="Nombre Viejo")
        await repo.add(carrera)
        await db_session.flush()

        await repo.update(carrera, {"nombre": "Nombre Nuevo"})
        await db_session.flush()

        loaded = await repo.get_by_id(carrera.id)
        assert loaded.nombre == "Nombre Nuevo"


# ---------------------------------------------------------------------------
# Tests: Unicidad por tenant
# ---------------------------------------------------------------------------


class TestCarreraRepoUnicidadTenant:
    """Validar que el mismo código en distintos tenants es válido."""

    @pytest.mark.asyncio
    async def test_mismo_codigo_distinto_tenant_es_valido(
        self, db_session, tenant, tenant_b
    ):
        """El mismo código puede existir en tenants distintos."""
        repo_a = CarreraRepository(db_session, tenant.id)
        repo_b = CarreraRepository(db_session, tenant_b.id)

        carrera_a = Carrera(codigo="TUPAD", nombre="TUPAD en A")
        carrera_b = Carrera(codigo="TUPAD", nombre="TUPAD en B")
        await repo_a.add(carrera_a)
        await repo_b.add(carrera_b)
        await db_session.flush()

        assert carrera_a.id != carrera_b.id

        # get_by_codigo solo devuelve el del tenant correcto
        found_a = await repo_a.get_by_codigo("TUPAD")
        found_b = await repo_b.get_by_codigo("TUPAD")
        assert found_a.id == carrera_a.id
        assert found_b.id == carrera_b.id


# ---------------------------------------------------------------------------
# Tests: Lista filtrada por estado
# ---------------------------------------------------------------------------


class TestCarreraRepoListByEstado:
    """Validar list_by_estado con diferentes filtros."""

    @pytest.mark.asyncio
    async def test_list_sin_filtro_devuelve_todas(self, db_session, tenant):
        """list_by_estado(None) devuelve todas las carreras del tenant."""
        repo = CarreraRepository(db_session, tenant.id)

        c1 = Carrera(codigo="ACT", nombre="Activa", estado=CarreraEstado.activa)
        c2 = Carrera(codigo="INA", nombre="Inactiva", estado=CarreraEstado.inactiva)
        await repo.add(c1)
        await repo.add(c2)
        await db_session.flush()

        result = await repo.list_by_estado()
        codigos = {c.codigo for c in result}
        assert "ACT" in codigos
        assert "INA" in codigos

    @pytest.mark.asyncio
    async def test_list_filtrado_por_activa(self, db_session, tenant):
        """list_by_estado(Activa) devuelve solo las activas."""
        repo = CarreraRepository(db_session, tenant.id)

        c1 = Carrera(codigo="FILT_ACT", nombre="Activa", estado=CarreraEstado.activa)
        c2 = Carrera(codigo="FILT_INA", nombre="Inactiva", estado=CarreraEstado.inactiva)
        await repo.add(c1)
        await repo.add(c2)
        await db_session.flush()

        result = await repo.list_by_estado(CarreraEstado.activa)
        codigos = {c.codigo for c in result}
        assert "FILT_ACT" in codigos
        assert "FILT_INA" not in codigos

    @pytest.mark.asyncio
    async def test_list_no_devuelve_de_otro_tenant(self, db_session, tenant, tenant_b):
        """list_by_estado() no devuelve carreras de otro tenant."""
        repo_a = CarreraRepository(db_session, tenant.id)
        repo_b = CarreraRepository(db_session, tenant_b.id)

        carrera_b = Carrera(codigo="SOLO_B", nombre="Solo en B")
        await repo_b.add(carrera_b)
        await db_session.flush()

        result_a = await repo_a.list_by_estado()
        codigos_a = {c.codigo for c in result_a}
        assert "SOLO_B" not in codigos_a
