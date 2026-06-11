"""
tests/test_liquidacion_service.py — TDD tests para LiquidacionService.calcular_periodo (C-18).

Strict TDD:
  6.2 RED: test_calcular_periodo_formula_base_plus_n_comisiones
      GREEN: implementar calcular_periodo
      TRIANGULATE: test_calcular_sin_plus,
                   test_calcular_nexo_flag,
                   test_calcular_excluye_facturantes
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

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


# ---------------------------------------------------------------------------
# Helpers de datos
# ---------------------------------------------------------------------------


async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"liq-svc-{uuid.uuid4().hex[:8]}", nombre="LiqSvc Test", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(tenant_id=tenant_id, codigo=f"CAR{uuid.uuid4().hex[:4]}", nombre="Carrera Test", estado=CarreraEstado.activa)
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    c = Cohorte(
        tenant_id=tenant_id, carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date(2025, 1, 1), estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_rol(session, tenant_id, nombre):
    from app.models.rol import Rol
    r = Rol(tenant_id=tenant_id, nombre=nombre)
    session.add(r)
    await session.flush()
    return r


async def _make_usuario(session, tenant_id, facturador=False):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"liq-u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_id,
        facturador=facturador,
    )
    session.add(u)
    await session.flush()
    return u


async def _make_asignacion(session, tenant_id, usuario_id, rol_id, cohorte_id, comisiones=None):
    from app.models.asignacion import Asignacion
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        cohorte_id=cohorte_id,
        comisiones=comisiones or ["C1"],
        desde=date(2025, 1, 1),
    )
    session.add(a)
    await session.flush()
    return a


async def _make_salario_base(session, tenant_id, rol, monto):
    from app.models.liquidacion import SalarioBase
    sb = SalarioBase(
        tenant_id=tenant_id,
        rol=rol,
        monto=monto,
        desde=date(2025, 1, 1),
    )
    session.add(sb)
    await session.flush()
    return sb


async def _make_salario_plus(session, tenant_id, grupo, rol, monto):
    from app.models.liquidacion import SalarioPlus
    sp = SalarioPlus(
        tenant_id=tenant_id,
        grupo=grupo,
        rol=rol,
        monto=monto,
        desde=date(2025, 1, 1),
    )
    session.add(sp)
    await session.flush()
    return sp


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestCalcularPeriodo:
    """LiquidacionService.calcular_periodo — RED → GREEN → TRIANGULATE."""

    @pytest.mark.asyncio
    async def test_calcular_periodo_formula_base_plus_n_comisiones(self, db_session):
        """RED test: total = base(rol) + plus(rol) × N_comisiones."""
        from app.schemas.liquidacion import CalcularPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant = await _make_tenant(db_session)
        carrera = await _make_carrera(db_session, tenant.id)
        cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
        rol = await _make_rol(db_session, tenant.id, "PROFESOR")
        actor = await _make_usuario(db_session, tenant.id)
        docente = await _make_usuario(db_session, tenant.id)
        await _make_asignacion(db_session, tenant.id, docente.id, rol.id, cohorte.id, comisiones=["C1", "C2"])
        await _make_salario_base(db_session, tenant.id, "PROFESOR", 10000)
        await _make_salario_plus(db_session, tenant.id, "PROG", "PROFESOR", 2000)

        service = LiquidacionService(db_session, tenant.id)
        req = CalcularPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-07")
        results = await service.calcular_periodo(actor_id=actor.id, req=req)

        assert len(results) == 1
        liq = results[0]
        assert liq.usuario_id == docente.id
        # base=10000, plus=2000×2comisiones=4000, total=14000
        assert liq.monto_base == Decimal("10000")
        assert liq.monto_plus == Decimal("4000")
        assert liq.total == Decimal("14000")

    @pytest.mark.asyncio
    async def test_calcular_sin_plus(self, db_session):
        """TRIANGULATE: sin SalarioPlus, total = solo base."""
        from app.schemas.liquidacion import CalcularPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant = await _make_tenant(db_session)
        carrera = await _make_carrera(db_session, tenant.id)
        cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
        rol = await _make_rol(db_session, tenant.id, "TUTOR")
        actor = await _make_usuario(db_session, tenant.id)
        docente = await _make_usuario(db_session, tenant.id)
        await _make_asignacion(db_session, tenant.id, docente.id, rol.id, cohorte.id, comisiones=["C1"])
        await _make_salario_base(db_session, tenant.id, "TUTOR", 8000)

        service = LiquidacionService(db_session, tenant.id)
        req = CalcularPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-07")
        results = await service.calcular_periodo(actor_id=actor.id, req=req)

        assert len(results) == 1
        assert results[0].total == Decimal("8000")
        assert results[0].monto_plus == Decimal("0")

    @pytest.mark.asyncio
    async def test_calcular_nexo_flag(self, db_session):
        """TRIANGULATE: docente con rol 'nexo' tiene es_nexo=True."""
        from app.schemas.liquidacion import CalcularPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant = await _make_tenant(db_session)
        carrera = await _make_carrera(db_session, tenant.id)
        cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
        rol = await _make_rol(db_session, tenant.id, "nexo")
        actor = await _make_usuario(db_session, tenant.id)
        docente = await _make_usuario(db_session, tenant.id)
        await _make_asignacion(db_session, tenant.id, docente.id, rol.id, cohorte.id, comisiones=["C1"])
        await _make_salario_base(db_session, tenant.id, "nexo", 9000)

        service = LiquidacionService(db_session, tenant.id)
        req = CalcularPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-07")
        results = await service.calcular_periodo(actor_id=actor.id, req=req)

        assert len(results) == 1
        assert results[0].es_nexo is True

    @pytest.mark.asyncio
    async def test_calcular_excluye_facturantes(self, db_session):
        """TRIANGULATE: docente facturador tiene excluido_por_factura=True."""
        from app.schemas.liquidacion import CalcularPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant = await _make_tenant(db_session)
        carrera = await _make_carrera(db_session, tenant.id)
        cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
        rol = await _make_rol(db_session, tenant.id, "PROFESOR")
        actor = await _make_usuario(db_session, tenant.id)
        facturante = await _make_usuario(db_session, tenant.id, facturador=True)
        await _make_asignacion(db_session, tenant.id, facturante.id, rol.id, cohorte.id, comisiones=["C1"])
        await _make_salario_base(db_session, tenant.id, "PROFESOR", 10000)

        service = LiquidacionService(db_session, tenant.id)
        req = CalcularPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-07")
        results = await service.calcular_periodo(actor_id=actor.id, req=req)

        assert len(results) == 1
        assert results[0].excluido_por_factura is True
