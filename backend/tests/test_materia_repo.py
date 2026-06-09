"""
tests/test_materia_repo.py — TDD tests para MateriaRepository (C-06, Task 8.3).

Valida:
  - CRUD completo
  - unicidad por tenant (mismo código en distintos tenants es válido)
  - lista filtrada por estado

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.materia import Materia, MateriaEstado
from app.repositories.materia_repo import MateriaRepository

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
        slug=f"repo-mat-{uuid.uuid4().hex[:8]}",
        nombre="MateriaRepo Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"repo-mat-b-{uuid.uuid4().hex[:8]}",
        nombre="MateriaRepo Test B",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Tests: CRUD
# ---------------------------------------------------------------------------


class TestMateriaRepositoryCRUD:
    """Validar CRUD básico de MateriaRepository."""

    @pytest.mark.asyncio
    async def test_add_y_get_by_id(self, db_session, tenant):
        """add() persiste la materia y get_by_id() la recupera."""
        repo = MateriaRepository(db_session, tenant.id)
        materia = Materia(codigo="PROG_I", nombre="Programación I")
        await repo.add(materia)
        await db_session.flush()

        loaded = await repo.get_by_id(materia.id)
        assert loaded is not None
        assert loaded.codigo == "PROG_I"
        assert loaded.tenant_id == tenant.id

    @pytest.mark.asyncio
    async def test_get_by_id_otro_tenant_devuelve_none(self, db_session, tenant, tenant_b):
        """get_by_id() no devuelve entidades de otro tenant."""
        repo_a = MateriaRepository(db_session, tenant.id)
        repo_b = MateriaRepository(db_session, tenant_b.id)

        materia = Materia(codigo="AISLA", nombre="Aislamiento")
        await repo_a.add(materia)
        await db_session.flush()

        result = await repo_b.get_by_id(materia.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_codigo(self, db_session, tenant):
        """get_by_codigo() encuentra por código dentro del tenant."""
        repo = MateriaRepository(db_session, tenant.id)
        materia = Materia(codigo="DB_I", nombre="Base de Datos I")
        await repo.add(materia)
        await db_session.flush()

        found = await repo.get_by_codigo("DB_I")
        assert found is not None
        assert found.id == materia.id

    @pytest.mark.asyncio
    async def test_get_by_codigo_no_existe_devuelve_none(self, db_session, tenant):
        """get_by_codigo() devuelve None para un código inexistente."""
        repo = MateriaRepository(db_session, tenant.id)
        found = await repo.get_by_codigo("NOEXISTE_CODIGO")
        assert found is None

    @pytest.mark.asyncio
    async def test_update_aplica_cambios(self, db_session, tenant):
        """update() aplica los cambios a la entidad."""
        repo = MateriaRepository(db_session, tenant.id)
        materia = Materia(codigo="OLD_M", nombre="Nombre Viejo")
        await repo.add(materia)
        await db_session.flush()

        await repo.update(materia, {"nombre": "Nombre Nuevo"})
        await db_session.flush()

        loaded = await repo.get_by_id(materia.id)
        assert loaded.nombre == "Nombre Nuevo"


# ---------------------------------------------------------------------------
# Tests: Unicidad por tenant
# ---------------------------------------------------------------------------


class TestMateriaRepoUnicidadTenant:
    """Validar aislamiento de unicidad por tenant."""

    @pytest.mark.asyncio
    async def test_mismo_codigo_distinto_tenant_es_valido(
        self, db_session, tenant, tenant_b
    ):
        """El mismo código en tenants distintos no viola la unicidad."""
        repo_a = MateriaRepository(db_session, tenant.id)
        repo_b = MateriaRepository(db_session, tenant_b.id)

        m_a = Materia(codigo="PROG_I", nombre="Prog I en A")
        m_b = Materia(codigo="PROG_I", nombre="Prog I en B")
        await repo_a.add(m_a)
        await repo_b.add(m_b)
        await db_session.flush()

        assert m_a.id != m_b.id

        found_a = await repo_a.get_by_codigo("PROG_I")
        found_b = await repo_b.get_by_codigo("PROG_I")
        assert found_a.id == m_a.id
        assert found_b.id == m_b.id


# ---------------------------------------------------------------------------
# Tests: Lista filtrada por estado
# ---------------------------------------------------------------------------


class TestMateriaRepoListByEstado:
    """Validar list_by_estado con diferentes filtros."""

    @pytest.mark.asyncio
    async def test_list_sin_filtro_devuelve_todas(self, db_session, tenant):
        """list_by_estado(None) devuelve todas las materias del tenant."""
        repo = MateriaRepository(db_session, tenant.id)

        m1 = Materia(codigo="ACT_M", nombre="Activa", estado=MateriaEstado.activa)
        m2 = Materia(codigo="INA_M", nombre="Inactiva", estado=MateriaEstado.inactiva)
        await repo.add(m1)
        await repo.add(m2)
        await db_session.flush()

        result = await repo.list_by_estado()
        codigos = {m.codigo for m in result}
        assert "ACT_M" in codigos
        assert "INA_M" in codigos

    @pytest.mark.asyncio
    async def test_list_filtrado_por_activa(self, db_session, tenant):
        """list_by_estado(Activa) devuelve solo las activas."""
        repo = MateriaRepository(db_session, tenant.id)

        m1 = Materia(codigo="FILT_ACT_M", nombre="Activa F", estado=MateriaEstado.activa)
        m2 = Materia(codigo="FILT_INA_M", nombre="Inactiva F", estado=MateriaEstado.inactiva)
        await repo.add(m1)
        await repo.add(m2)
        await db_session.flush()

        result = await repo.list_by_estado(MateriaEstado.activa)
        codigos = {m.codigo for m in result}
        assert "FILT_ACT_M" in codigos
        assert "FILT_INA_M" not in codigos

    @pytest.mark.asyncio
    async def test_list_no_devuelve_de_otro_tenant(self, db_session, tenant, tenant_b):
        """list_by_estado() no devuelve materias de otro tenant."""
        repo_a = MateriaRepository(db_session, tenant.id)
        repo_b = MateriaRepository(db_session, tenant_b.id)

        m_b = Materia(codigo="SOLO_B_MAT", nombre="Solo en B")
        await repo_b.add(m_b)
        await db_session.flush()

        result_a = await repo_a.list_by_estado()
        codigos_a = {m.codigo for m in result_a}
        assert "SOLO_B_MAT" not in codigos_a
