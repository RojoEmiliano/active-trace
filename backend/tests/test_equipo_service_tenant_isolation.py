"""
tests/test_equipo_service_tenant_isolation.py — TDD tests for Fix 3: tenant isolation in equipo_service (fix-tenant-isolation-gaps).

Covers _validar_contexto_existe() which previously used session.get() + post-facto
tenant_id check. After the fix it delegates to MateriaRepository/CarreraRepository/CohorteRepository
with automatic tenant scope.

Scenarios:
  3.2 RED: materia_id from another tenant → HTTP 404
  3.4 TRIANGULATE: all three entities from the active tenant → no exception
  3.4 TRIANGULATE: carrera_id from another tenant → HTTP 404
  3.4 TRIANGULATE: cohorte_id from another tenant → HTTP 404
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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


async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"eq-iso-{uuid.uuid4().hex[:8]}",
        nombre="Equipo Isolation Test",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado

    m = Materia()
    m.tenant_id = tenant_id
    m.codigo = f"MAT{uuid.uuid4().hex[:6]}"
    m.nombre = "Materia Test"
    m.estado = MateriaEstado.activa
    session.add(m)
    await session.flush()
    return m


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado

    c = Carrera()
    c.tenant_id = tenant_id
    c.codigo = f"CAR{uuid.uuid4().hex[:6]}"
    c.nombre = "Carrera Test"
    c.estado = CarreraEstado.activa
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado

    co = Cohorte()
    co.tenant_id = tenant_id
    co.carrera_id = carrera_id
    co.nombre = f"2024-{uuid.uuid4().hex[:4]}"
    co.estado = CohorteEstado.activa
    co.vig_desde = date.today()
    session.add(co)
    await session.flush()
    return co


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_validar_contexto_materia_de_otro_tenant_retorna_404(db_session):
    """
    3.2 RED: _validar_contexto_existe() raises HTTP 404 when materia_id belongs
    to another tenant.

    BEFORE fix: session.get(Materia, id) finds the materia and then checks
    mat.tenant_id == self._tenant_id — but this was a post-facto check that
    could be bypassed in edge cases.
    AFTER fix: MateriaRepository(session, tenant_id).get_by_id(id) returns None
    for cross-tenant entities → raises HTTP 404 immediately.
    """
    tenant_a = await _make_tenant(db_session)
    tenant_b = await _make_tenant(db_session)

    # Materia belongs to tenant B
    materia_b = await _make_materia(db_session, tenant_b.id)
    # Carrera and Cohorte belong to tenant A (only materia is cross-tenant)
    carrera_a = await _make_carrera(db_session, tenant_a.id)
    cohorte_a = await _make_cohorte(db_session, tenant_a.id, carrera_a.id)
    await db_session.flush()

    from app.services.equipo_service import EquipoService

    service = EquipoService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service._validar_contexto_existe(
            materia_b.id,   # belongs to tenant B — should not be found by tenant A
            carrera_a.id,
            cohorte_a.id,
        )

    assert exc_info.value.status_code == 404, (
        f"Expected 404 for cross-tenant materia, got {exc_info.value.status_code}"
    )


@pytest.mark.asyncio
async def test_validar_contexto_carrera_de_otro_tenant_retorna_404(db_session):
    """
    3.4 TRIANGULATE: raises HTTP 404 when carrera_id belongs to another tenant.
    """
    tenant_a = await _make_tenant(db_session)
    tenant_b = await _make_tenant(db_session)

    materia_a = await _make_materia(db_session, tenant_a.id)
    carrera_b = await _make_carrera(db_session, tenant_b.id)
    cohorte_b = await _make_cohorte(db_session, tenant_b.id, carrera_b.id)
    await db_session.flush()

    from app.services.equipo_service import EquipoService

    service = EquipoService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service._validar_contexto_existe(
            materia_a.id,
            carrera_b.id,   # belongs to tenant B
            cohorte_b.id,
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_validar_contexto_cohorte_de_otro_tenant_retorna_404(db_session):
    """
    3.4 TRIANGULATE: raises HTTP 404 when cohorte_id belongs to another tenant.
    """
    tenant_a = await _make_tenant(db_session)
    tenant_b = await _make_tenant(db_session)

    materia_a = await _make_materia(db_session, tenant_a.id)
    carrera_a = await _make_carrera(db_session, tenant_a.id)
    carrera_b = await _make_carrera(db_session, tenant_b.id)
    cohorte_b = await _make_cohorte(db_session, tenant_b.id, carrera_b.id)
    await db_session.flush()

    from app.services.equipo_service import EquipoService

    service = EquipoService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service._validar_contexto_existe(
            materia_a.id,
            carrera_a.id,
            cohorte_b.id,   # belongs to tenant B
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_validar_contexto_todas_entidades_del_mismo_tenant_pasa(db_session):
    """
    3.4 TRIANGULATE: no exception raised when all three entities belong to the active tenant.
    Confirms the happy path still works after the fix.
    """
    tenant = await _make_tenant(db_session)

    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    await db_session.flush()

    from app.services.equipo_service import EquipoService

    service = EquipoService(db_session, tenant.id)

    # Should not raise
    await service._validar_contexto_existe(materia.id, carrera.id, cohorte.id)
