"""
tests/test_materia_model.py — TDD tests para el modelo Materia (C-06, Task 7.3).

Valida:
  - campos requeridos y defaults
  - unicidad (tenant_id, codigo) a nivel DB
  - estado enum Activa/Inactiva
  - estructura de la tabla

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.materia import Materia, MateriaEstado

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
        slug=f"model-materia-{uuid.uuid4().hex[:8]}",
        nombre="Materia Model Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Tests: Campos y defaults
# ---------------------------------------------------------------------------


class TestMateriaCreation:
    """Validar campos requeridos, defaults y construcción del modelo."""

    @pytest.mark.asyncio
    async def test_materia_tiene_uuid_antes_de_flush(self, db_session, tenant):
        """El id UUID v4 se genera antes del flush."""
        materia = Materia(
            codigo="PROG_I",
            nombre="Programación I",
            tenant_id=tenant.id,
        )
        assert materia.id is not None
        assert isinstance(materia.id, uuid.UUID)
        assert materia.id.version == 4

    @pytest.mark.asyncio
    async def test_materia_estado_default_activa(self, db_session, tenant):
        """El estado por defecto es Activa."""
        materia = Materia(
            codigo="PROG_I",
            nombre="Programación I",
            tenant_id=tenant.id,
        )
        assert materia.estado == MateriaEstado.activa

    @pytest.mark.asyncio
    async def test_materia_persiste_correctamente(self, db_session, tenant):
        """Materia se persiste con todos los campos y deleted_at=None."""
        from sqlalchemy import select

        materia = Materia(
            codigo="PROG_I",
            nombre="Programación I",
            tenant_id=tenant.id,
        )
        db_session.add(materia)
        await db_session.commit()
        row_id = materia.id

        result = await db_session.execute(
            select(Materia).where(Materia.id == row_id)
        )
        loaded = result.scalar_one()

        assert loaded.codigo == "PROG_I"
        assert loaded.nombre == "Programación I"
        assert loaded.estado == MateriaEstado.activa
        assert loaded.tenant_id == tenant.id
        assert loaded.deleted_at is None

    @pytest.mark.asyncio
    async def test_materia_codigo_diferente_misma_tenant(self, db_session, tenant):
        """Dos materias con códigos distintos en el mismo tenant son válidas."""
        m1 = Materia(codigo="PROG_I", nombre="Programación I", tenant_id=tenant.id)
        m2 = Materia(codigo="PROG_II", nombre="Programación II", tenant_id=tenant.id)
        db_session.add(m1)
        db_session.add(m2)
        await db_session.flush()
        assert m1.id != m2.id


# ---------------------------------------------------------------------------
# Tests: Unicidad
# ---------------------------------------------------------------------------


class TestMateriaUnicidad:
    """Validar unicidad (tenant_id, codigo) a nivel de DB."""

    @pytest.mark.asyncio
    async def test_codigo_duplicado_mismo_tenant_falla(self, db_session, tenant):
        """Mismo codigo en el mismo tenant viola el constraint único."""
        m1 = Materia(codigo="DUP", nombre="Primera", tenant_id=tenant.id)
        m2 = Materia(codigo="DUP", nombre="Segunda", tenant_id=tenant.id)
        db_session.add(m1)
        await db_session.flush()

        db_session.add(m2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    @pytest.mark.asyncio
    async def test_codigo_duplicado_otro_tenant_es_valido(self, db_session, tenant):
        """El mismo código en distintos tenants es válido."""
        from app.models.tenant import Tenant, TenantEstado

        tenant_b = Tenant(
            slug=f"mat-tenant-b-{uuid.uuid4().hex[:8]}",
            nombre="Tenant B Materias",
            estado=TenantEstado.activo,
        )
        db_session.add(tenant_b)
        await db_session.flush()

        m_a = Materia(codigo="PROG_I", nombre="Prog I en A", tenant_id=tenant.id)
        m_b = Materia(codigo="PROG_I", nombre="Prog I en B", tenant_id=tenant_b.id)
        db_session.add(m_a)
        db_session.add(m_b)
        await db_session.flush()  # No debe lanzar excepción

        assert m_a.id != m_b.id


# ---------------------------------------------------------------------------
# Tests: Estado enum
# ---------------------------------------------------------------------------


class TestMateriaEstado:
    """Validar cambios de estado Activa/Inactiva."""

    @pytest.mark.asyncio
    async def test_materia_se_desactiva(self, db_session, tenant):
        """Una materia puede cambiar de Activa a Inactiva."""
        from sqlalchemy import select

        materia = Materia(
            codigo="INACT_MAT",
            nombre="Materia a Desactivar",
            tenant_id=tenant.id,
        )
        db_session.add(materia)
        await db_session.commit()
        row_id = materia.id

        materia.estado = MateriaEstado.inactiva
        await db_session.commit()

        result = await db_session.execute(
            select(Materia).where(Materia.id == row_id)
        )
        loaded = result.scalar_one()
        assert loaded.estado == MateriaEstado.inactiva
        assert loaded.deleted_at is None


# ---------------------------------------------------------------------------
# Tests: Estructura de la tabla
# ---------------------------------------------------------------------------


class TestMateriaTablaSchema:
    """Validar columnas esperadas en la tabla materia."""

    def test_materia_tiene_columnas_correctas(self):
        """La tabla materia tiene todas las columnas requeridas."""
        table = Materia.__table__
        column_names = {col.name for col in table.columns}
        expected = {
            "id", "tenant_id", "codigo", "nombre", "estado",
            "created_at", "updated_at", "deleted_at",
        }
        assert expected == column_names

    def test_materia_tiene_tenant_id(self):
        """Materia tiene tenant_id (TenantMixin requerido)."""
        table = Materia.__table__
        column_names = {col.name for col in table.columns}
        assert "tenant_id" in column_names
