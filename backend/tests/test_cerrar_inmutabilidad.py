"""
tests/test_cerrar_inmutabilidad.py — TDD tests para LiquidacionService.cerrar_periodo (C-18).

Strict TDD:
  6.3 RED: test_cerrar_cambia_estado_a_cerrada
      GREEN: implementar cerrar_periodo
      TRIANGULATE: test_cerrar_ya_cerrada_devuelve_error_409
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from fastapi import HTTPException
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


async def _seed_liquidacion_abierta(session, tenant_id, cohorte_id, usuario_id, periodo):
    from app.models.liquidacion import Liquidacion, LiquidacionEstado
    liq = Liquidacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        cohorte_id=cohorte_id,
        periodo=periodo,
        rol="PROFESOR",
        monto_base=Decimal("10000"),
        monto_plus=Decimal("0"),
        total=Decimal("10000"),
        es_nexo=False,
        excluido_por_factura=False,
        estado=LiquidacionEstado.abierta,
    )
    session.add(liq)
    await session.flush()
    return liq


async def _make_base_entities(session):
    from app.models.tenant import Tenant, TenantEstado
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    tenant = Tenant(slug=f"cerr-{uuid.uuid4().hex[:8]}", nombre="Cerrar Test", estado=TenantEstado.activo)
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

    email = f"cerr-u-{uuid.uuid4().hex[:8]}@t.com"
    usuario = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant.id,
    )
    session.add(usuario)
    await session.flush()

    return tenant, cohorte, usuario


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestCerrarPeriodo:
    """LiquidacionService.cerrar_periodo — RED → GREEN → TRIANGULATE."""

    @pytest.mark.asyncio
    async def test_cerrar_cambia_estado_a_cerrada(self, db_session):
        """RED test: cerrar_periodo transiciona todas las liquidaciones a 'cerrada'."""
        from app.models.liquidacion import LiquidacionEstado
        from app.repositories.liquidacion_repo import LiquidacionRepository
        from app.schemas.liquidacion import CerrarPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant, cohorte, usuario = await _make_base_entities(db_session)
        await _seed_liquidacion_abierta(db_session, tenant.id, cohorte.id, usuario.id, "2025-07")

        service = LiquidacionService(db_session, tenant.id)
        req = CerrarPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-07")
        result = await service.cerrar_periodo(actor_id=usuario.id, req=req)

        assert result["cerradas"] == 1

        repo = LiquidacionRepository(db_session, tenant.id)
        rows = await repo.get_by_periodo(cohorte.id, "2025-07")
        assert all(r.estado == LiquidacionEstado.cerrada for r in rows)

    @pytest.mark.asyncio
    async def test_cerrar_ya_cerrada_devuelve_error_409(self, db_session):
        """TRIANGULATE: cerrar un período ya cerrado devuelve 409 Conflict (RN-22)."""
        from app.models.liquidacion import LiquidacionEstado, Liquidacion
        from app.schemas.liquidacion import CerrarPeriodoRequest
        from app.services.liquidacion_service import LiquidacionService

        tenant, cohorte, usuario = await _make_base_entities(db_session)

        liq = Liquidacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            cohorte_id=cohorte.id,
            periodo="2025-06",
            rol="PROFESOR",
            monto_base=Decimal("10000"),
            monto_plus=Decimal("0"),
            total=Decimal("10000"),
            es_nexo=False,
            excluido_por_factura=False,
            estado=LiquidacionEstado.cerrada,
        )
        db_session.add(liq)
        await db_session.flush()

        service = LiquidacionService(db_session, tenant.id)
        req = CerrarPeriodoRequest(cohorte_id=cohorte.id, periodo="2025-06")

        with pytest.raises(HTTPException) as exc_info:
            await service.cerrar_periodo(actor_id=usuario.id, req=req)

        assert exc_info.value.status_code == 409
