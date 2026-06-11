"""
tests/test_kpis.py — TDD tests para LiquidacionService.get_kpis (C-18).

Strict TDD:
  6.4 RED: test_kpis_segmenta_general_nexo_factura
      GREEN: implementar get_kpis
      TRIANGULATE: test_kpis_sin_facturantes, test_kpis_total_incluye_nexo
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
# Helpers
# ---------------------------------------------------------------------------


async def _make_base_entities(session):
    from app.models.tenant import Tenant, TenantEstado
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    tenant = Tenant(slug=f"kpi-{uuid.uuid4().hex[:8]}", nombre="KPI Test", estado=TenantEstado.activo)
    session.add(tenant)
    await session.flush()

    carrera = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Carr", estado=CarreraEstado.activa)
    session.add(carrera)
    await session.flush()

    cohorte = Cohorte(
        tenant_id=tenant.id, carrera_id=carrera.id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date(2025, 1, 1), estado=CohorteEstado.activa,
    )
    session.add(cohorte)
    await session.flush()

    def _u(facturador=False):
        email = f"kpi-u-{uuid.uuid4().hex[:8]}@t.com"
        return Usuario(
            email=email,
            email_lookup_hash=compute_email_lookup_hash(email),
            password_hash=hash_password("P!"),
            tenant_id=tenant.id,
            facturador=facturador,
        )

    return tenant, cohorte, _u


async def _add_liquidacion(session, tenant_id, cohorte_id, usuario, periodo, total, es_nexo=False, excluido=False):
    from app.models.liquidacion import Liquidacion, LiquidacionEstado
    liq = Liquidacion(
        tenant_id=tenant_id,
        usuario_id=usuario.id,
        cohorte_id=cohorte_id,
        periodo=periodo,
        rol="nexo" if es_nexo else "PROFESOR",
        monto_base=total,
        monto_plus=Decimal("0"),
        total=total,
        es_nexo=es_nexo,
        excluido_por_factura=excluido,
        estado=LiquidacionEstado.cerrada,
    )
    session.add(liq)
    await session.flush()
    return liq


async def _add_factura(session, tenant_id, usuario_id, periodo, monto):
    from app.models.factura import Factura, FacturaEstado
    f = Factura(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        periodo=periodo,
        detalle="Test",
        monto=monto,
        estado=FacturaEstado.pendiente,
    )
    session.add(f)
    await session.flush()
    return f


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestKpis:
    """LiquidacionService.get_kpis — RED → GREEN → TRIANGULATE."""

    @pytest.mark.asyncio
    async def test_kpis_segmenta_general_nexo_factura(self, db_session):
        """RED test: KPIs segmentan correctamente general/nexo/facturantes."""
        from app.services.liquidacion_service import LiquidacionService

        tenant, cohorte, _u = await _make_base_entities(db_session)

        u_normal = _u()
        u_nexo = _u()
        u_fact = _u(facturador=True)
        db_session.add_all([u_normal, u_nexo, u_fact])
        await db_session.flush()

        await _add_liquidacion(db_session, tenant.id, cohorte.id, u_normal, "2025-07", Decimal("10000"))
        await _add_liquidacion(db_session, tenant.id, cohorte.id, u_nexo, "2025-07", Decimal("9000"), es_nexo=True)
        await _add_liquidacion(db_session, tenant.id, cohorte.id, u_fact, "2025-07", Decimal("8000"), excluido=True)
        await _add_factura(db_session, tenant.id, u_fact.id, "2025-07", Decimal("8000"))

        service = LiquidacionService(db_session, tenant.id)
        kpis = await service.get_kpis(cohorte_id=cohorte.id, periodo="2025-07")

        assert kpis.total_general == Decimal("19000")  # normal + nexo (ambos no excluidos)
        assert kpis.total_nexo == Decimal("9000")
        assert kpis.total_facturantes == Decimal("8000")
        assert kpis.docentes_liquidados == 2
        assert kpis.docentes_facturantes == 1

    @pytest.mark.asyncio
    async def test_kpis_sin_facturantes(self, db_session):
        """TRIANGULATE: sin facturas, total_facturantes=0 y docentes_facturantes=0."""
        from app.services.liquidacion_service import LiquidacionService

        tenant, cohorte, _u = await _make_base_entities(db_session)
        u1 = _u()
        db_session.add(u1)
        await db_session.flush()
        await _add_liquidacion(db_session, tenant.id, cohorte.id, u1, "2025-08", Decimal("12000"))

        service = LiquidacionService(db_session, tenant.id)
        kpis = await service.get_kpis(cohorte_id=cohorte.id, periodo="2025-08")

        assert kpis.total_facturantes == Decimal("0")
        assert kpis.docentes_facturantes == 0
        assert kpis.total_general == Decimal("12000")

    @pytest.mark.asyncio
    async def test_kpis_total_incluye_nexo(self, db_session):
        """TRIANGULATE: total_general incluye a los docentes nexo (RN-36)."""
        from app.services.liquidacion_service import LiquidacionService

        tenant, cohorte, _u = await _make_base_entities(db_session)
        u_nexo = _u()
        db_session.add(u_nexo)
        await db_session.flush()
        await _add_liquidacion(db_session, tenant.id, cohorte.id, u_nexo, "2025-09", Decimal("9000"), es_nexo=True)

        service = LiquidacionService(db_session, tenant.id)
        kpis = await service.get_kpis(cohorte_id=cohorte.id, periodo="2025-09")

        # nexo está incluido en total_general
        assert kpis.total_general == Decimal("9000")
        assert kpis.total_nexo == Decimal("9000")
        assert kpis.docentes_liquidados == 1
