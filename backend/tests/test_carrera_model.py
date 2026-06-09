"""
tests/test_carrera_model.py — TDD tests para el modelo Carrera (C-06, Task 7.1).

Valida:
  - campos requeridos y defaults
  - unicidad (tenant_id, codigo) a nivel DB
  - soft delete via deleted_at (no hard delete)
  - estado enum Activa/Inactiva

Strict TDD:
  - Safety net: tablas creadas antes, rollback al final
  - RED → GREEN → TRIANGULATE para cada comportamiento
"""
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.carrera import Carrera, CarreraEstado

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def all_tables(test_engine):
    """Crea todas las tablas (modelos registrados en Base.metadata)."""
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
        slug=f"model-carrera-{uuid.uuid4().hex[:8]}",
        nombre="Carrera Model Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Tests: Campos y defaults
# ---------------------------------------------------------------------------


class TestCarreraCreation:
    """Validar campos requeridos, defaults y construcción del modelo."""

    @pytest.mark.asyncio
    async def test_carrera_tiene_uuid_antes_de_flush(self, db_session, tenant):
        """El id UUID v4 se genera antes del flush (UUIDPrimaryKeyMixin)."""
        carrera = Carrera(
            codigo="TUPAD",
            nombre="Tecnicatura Universitaria en Programación",
            tenant_id=tenant.id,
        )
        assert carrera.id is not None
        assert isinstance(carrera.id, uuid.UUID)
        assert carrera.id.version == 4

    @pytest.mark.asyncio
    async def test_carrera_estado_default_activa(self, db_session, tenant):
        """El estado por defecto es Activa."""
        carrera = Carrera(
            codigo="TEST_DEF",
            nombre="Test Default Estado",
            tenant_id=tenant.id,
        )
        assert carrera.estado == CarreraEstado.activa

    @pytest.mark.asyncio
    async def test_carrera_persiste_correctamente(self, db_session, tenant):
        """Carrera se persiste con todos los campos y deleted_at=None."""
        from sqlalchemy import select

        carrera = Carrera(
            codigo="TUPAD",
            nombre="Tecnicatura Universitaria en Programación",
            tenant_id=tenant.id,
        )
        db_session.add(carrera)
        await db_session.commit()
        row_id = carrera.id

        result = await db_session.execute(
            select(Carrera).where(Carrera.id == row_id)
        )
        loaded = result.scalar_one()

        assert loaded.codigo == "TUPAD"
        assert loaded.nombre == "Tecnicatura Universitaria en Programación"
        assert loaded.estado == CarreraEstado.activa
        assert loaded.tenant_id == tenant.id
        assert loaded.created_at is not None
        assert loaded.updated_at is not None
        assert loaded.deleted_at is None

    @pytest.mark.asyncio
    async def test_carrera_codigo_diferente_misma_tenant(self, db_session, tenant):
        """Dos carreras con códigos distintos en el mismo tenant son válidas."""
        c1 = Carrera(codigo="TUPAD", nombre="Tecnicatura", tenant_id=tenant.id)
        c2 = Carrera(codigo="INGA", nombre="Ingeniería Ambiental", tenant_id=tenant.id)
        db_session.add(c1)
        db_session.add(c2)
        await db_session.flush()
        # No debe lanzar excepción
        assert c1.id != c2.id


# ---------------------------------------------------------------------------
# Tests: Unicidad
# ---------------------------------------------------------------------------


class TestCarreraUnicidad:
    """Validar unicidad (tenant_id, codigo) a nivel de DB."""

    @pytest.mark.asyncio
    async def test_codigo_duplicado_mismo_tenant_falla(self, db_session, tenant):
        """Mismo codigo en el mismo tenant viola el constraint único."""
        c1 = Carrera(codigo="DUP", nombre="Primera", tenant_id=tenant.id)
        c2 = Carrera(codigo="DUP", nombre="Segunda", tenant_id=tenant.id)
        db_session.add(c1)
        await db_session.flush()

        db_session.add(c2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    @pytest.mark.asyncio
    async def test_codigo_duplicado_otro_tenant_es_valido(self, test_engine, db_session, tenant):
        """El mismo código en distintos tenants es válido (unicidad por tenant)."""
        from app.models.tenant import Tenant, TenantEstado

        tenant_b = Tenant(
            slug=f"tenant-b-{uuid.uuid4().hex[:8]}",
            nombre="Tenant B",
            estado=TenantEstado.activo,
        )
        db_session.add(tenant_b)
        await db_session.flush()

        c_a = Carrera(codigo="TUPAD", nombre="TUPAD en Tenant A", tenant_id=tenant.id)
        c_b = Carrera(codigo="TUPAD", nombre="TUPAD en Tenant B", tenant_id=tenant_b.id)
        db_session.add(c_a)
        db_session.add(c_b)
        await db_session.flush()  # No debe lanzar excepción

        assert c_a.id != c_b.id


# ---------------------------------------------------------------------------
# Tests: Soft delete
# ---------------------------------------------------------------------------


class TestCarreraSoftDelete:
    """Validar que soft delete via deleted_at no elimina la fila físicamente."""

    @pytest.mark.asyncio
    async def test_soft_delete_no_elimina_fila(self, test_engine, db_session, tenant):
        """Setear deleted_at deja la fila en la DB — no es un DELETE físico."""
        carrera = Carrera(
            codigo="SOFT_DEL",
            nombre="Soft Delete Test",
            tenant_id=tenant.id,
        )
        db_session.add(carrera)
        await db_session.commit()
        row_id = carrera.id

        # Soft delete
        carrera.deleted_at = datetime.now(timezone.utc)
        await db_session.commit()

        # Verificar que la fila sigue existiendo
        async with test_engine.connect() as conn:
            result = await conn.execute(
                text("SELECT deleted_at FROM carrera WHERE id = :id"),
                {"id": str(row_id)},
            )
            row = result.fetchone()
            assert row is not None, "La fila debe seguir existiendo (soft delete)"
            assert row[0] is not None, "deleted_at debe estar seteado"

    @pytest.mark.asyncio
    async def test_estado_inactiva_no_borra_fila(self, db_session, tenant):
        """Cambiar estado a Inactiva no elimina la fila."""
        from sqlalchemy import select

        carrera = Carrera(
            codigo="INACT_TEST",
            nombre="Inactiva Test",
            tenant_id=tenant.id,
        )
        db_session.add(carrera)
        await db_session.commit()
        row_id = carrera.id

        carrera.estado = CarreraEstado.inactiva
        await db_session.commit()

        result = await db_session.execute(
            select(Carrera).where(Carrera.id == row_id)
        )
        loaded = result.scalar_one()
        assert loaded.estado == CarreraEstado.inactiva
        assert loaded.deleted_at is None


# ---------------------------------------------------------------------------
# Tests: Estructura de la tabla
# ---------------------------------------------------------------------------


class TestCarreraTablaSchema:
    """Validar que la tabla tiene las columnas esperadas."""

    def test_carrera_tiene_columnas_correctas(self):
        """La tabla carrera tiene todas las columnas requeridas."""
        table = Carrera.__table__
        column_names = {col.name for col in table.columns}
        expected = {
            "id", "tenant_id", "codigo", "nombre", "estado",
            "created_at", "updated_at", "deleted_at",
        }
        assert expected == column_names

    def test_carrera_tiene_tenant_id(self):
        """Carrera tiene tenant_id (TenantMixin requerido)."""
        table = Carrera.__table__
        column_names = {col.name for col in table.columns}
        assert "tenant_id" in column_names
