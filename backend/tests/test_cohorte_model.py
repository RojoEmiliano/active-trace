"""
tests/test_cohorte_model.py — TDD tests para el modelo Cohorte (C-06, Task 7.2).

Valida:
  - FK carrera_id obligatoria
  - unicidad (tenant_id, carrera_id, nombre)
  - campos de vigencia (vig_desde, vig_hasta nullable)
  - soft delete
  - estado enum

Strict TDD: RED → GREEN → TRIANGULATE para cada comportamiento.
"""
import uuid
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.cohorte import Cohorte, CohorteEstado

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
        slug=f"model-cohorte-{uuid.uuid4().hex[:8]}",
        nombre="Cohorte Model Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def carrera(db_session, tenant):
    from app.models.carrera import Carrera, CarreraEstado

    c = Carrera(
        codigo="TUPAD",
        nombre="Tecnicatura en Programación",
        tenant_id=tenant.id,
        estado=CarreraEstado.activa,
    )
    db_session.add(c)
    await db_session.flush()
    return c


# ---------------------------------------------------------------------------
# Tests: Campos y defaults
# ---------------------------------------------------------------------------


class TestCohorteCreation:
    """Validar campos, defaults y construcción del modelo Cohorte."""

    @pytest.mark.asyncio
    async def test_cohorte_tiene_uuid_antes_de_flush(self, db_session, tenant, carrera):
        """El id UUID v4 se genera antes del flush."""
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        assert cohorte.id is not None
        assert isinstance(cohorte.id, uuid.UUID)
        assert cohorte.id.version == 4

    @pytest.mark.asyncio
    async def test_cohorte_estado_default_activa(self, db_session, tenant, carrera):
        """El estado por defecto es Activa."""
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        assert cohorte.estado == CohorteEstado.activa

    @pytest.mark.asyncio
    async def test_cohorte_vig_hasta_default_none(self, db_session, tenant, carrera):
        """vig_hasta por defecto es None (vigencia abierta)."""
        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        assert cohorte.vig_hasta is None

    @pytest.mark.asyncio
    async def test_cohorte_persiste_correctamente(self, db_session, tenant, carrera):
        """Cohorte se persiste con todos los campos correctamente."""
        from sqlalchemy import select

        cohorte = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            vig_hasta=date(2026, 12, 31),
            tenant_id=tenant.id,
        )
        db_session.add(cohorte)
        await db_session.commit()
        row_id = cohorte.id

        result = await db_session.execute(
            select(Cohorte).where(Cohorte.id == row_id)
        )
        loaded = result.scalar_one()

        assert loaded.carrera_id == carrera.id
        assert loaded.nombre == "MAR-2026"
        assert loaded.anio == 2026
        assert loaded.vig_desde == date(2026, 3, 1)
        assert loaded.vig_hasta == date(2026, 12, 31)
        assert loaded.estado == CohorteEstado.activa
        assert loaded.tenant_id == tenant.id
        assert loaded.deleted_at is None


# ---------------------------------------------------------------------------
# Tests: FK carrera_id obligatoria
# ---------------------------------------------------------------------------


class TestCohorteCarreraFK:
    """Validar que carrera_id es requerida y referencial."""

    @pytest.mark.asyncio
    async def test_cohorte_sin_carrera_falla(self, db_session, tenant):
        """Cohorte sin carrera_id falla con IntegrityError."""
        cohorte = Cohorte(
            nombre="SIN-CARRERA",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        db_session.add(cohorte)
        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    @pytest.mark.asyncio
    async def test_cohorte_carrera_id_inexistente_falla(self, db_session, tenant):
        """FK a una carrera que no existe falla con IntegrityError."""
        cohorte = Cohorte(
            carrera_id=uuid.uuid4(),  # UUID inexistente
            nombre="FK-INVALID",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        db_session.add(cohorte)
        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()


# ---------------------------------------------------------------------------
# Tests: Unicidad
# ---------------------------------------------------------------------------


class TestCohorteUnicidad:
    """Validar unicidad (tenant_id, carrera_id, nombre)."""

    @pytest.mark.asyncio
    async def test_nombre_duplicado_misma_carrera_falla(self, db_session, tenant, carrera):
        """Mismo nombre en la misma carrera del tenant viola el constraint."""
        c1 = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        c2 = Cohorte(
            carrera_id=carrera.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 4, 1),
            tenant_id=tenant.id,
        )
        db_session.add(c1)
        await db_session.flush()

        db_session.add(c2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    @pytest.mark.asyncio
    async def test_mismo_nombre_carrera_distinta_es_valido(self, db_session, tenant):
        """El mismo nombre en carreras distintas es válido."""
        from app.models.carrera import Carrera, CarreraEstado

        carrera_a = Carrera(
            codigo="CA",
            nombre="Carrera A",
            tenant_id=tenant.id,
            estado=CarreraEstado.activa,
        )
        carrera_b = Carrera(
            codigo="CB",
            nombre="Carrera B",
            tenant_id=tenant.id,
            estado=CarreraEstado.activa,
        )
        db_session.add(carrera_a)
        db_session.add(carrera_b)
        await db_session.flush()

        c1 = Cohorte(
            carrera_id=carrera_a.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        c2 = Cohorte(
            carrera_id=carrera_b.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
            tenant_id=tenant.id,
        )
        db_session.add(c1)
        db_session.add(c2)
        await db_session.flush()  # No debe lanzar excepción

        assert c1.id != c2.id


# ---------------------------------------------------------------------------
# Tests: Estructura de la tabla
# ---------------------------------------------------------------------------


class TestCohorteTablaSchema:
    """Validar columnas esperadas en la tabla cohorte."""

    def test_cohorte_tiene_columnas_correctas(self):
        """La tabla cohorte tiene todas las columnas requeridas."""
        table = Cohorte.__table__
        column_names = {col.name for col in table.columns}
        expected = {
            "id", "tenant_id", "carrera_id", "nombre", "anio",
            "vig_desde", "vig_hasta", "estado",
            "created_at", "updated_at", "deleted_at",
        }
        assert expected == column_names

    def test_cohorte_tiene_tenant_id(self):
        """Cohorte tiene tenant_id (TenantMixin requerido)."""
        table = Cohorte.__table__
        column_names = {col.name for col in table.columns}
        assert "tenant_id" in column_names
