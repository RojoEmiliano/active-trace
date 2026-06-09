"""
tests/test_cohorte_service.py — TDD tests para CohorteService (C-06, Task 8.5).

Valida:
  - HTTP 422 en carrera inactiva
  - HTTP 409 en nombre duplicado en misma carrera
  - HTTP 404 en carrera inexistente
  - audit COHORTE_CREAR / COHORTE_MODIFICAR

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit_log import AuditLog
from app.models.carrera import Carrera, CarreraEstado
from app.models.cohorte import Cohorte, CohorteEstado
from app.schemas.cohorte import CohorteCreate, CohorteUpdate
from app.services.cohorte_service import CohorteService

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
        slug=f"svc-coh-{uuid.uuid4().hex[:8]}",
        nombre="CohorteService Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-coh-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def carrera_activa(db_session, tenant):
    c = Carrera(
        codigo="TUPAD",
        nombre="Tecnicatura en Programación",
        tenant_id=tenant.id,
        estado=CarreraEstado.activa,
    )
    db_session.add(c)
    await db_session.flush()
    return c


@pytest_asyncio.fixture
async def carrera_inactiva(db_session, tenant):
    c = Carrera(
        codigo="INACT",
        nombre="Carrera Inactiva",
        tenant_id=tenant.id,
        estado=CarreraEstado.inactiva,
    )
    db_session.add(c)
    await db_session.flush()
    return c


# ---------------------------------------------------------------------------
# Tests: Crear cohorte
# ---------------------------------------------------------------------------


class TestCohorteServiceCrear:
    """Validar lógica de negocio de CohorteService.crear()."""

    @pytest.mark.asyncio
    async def test_crear_cohorte_exitoso(self, db_session, tenant, actor, carrera_activa):
        """Crear cohorte en carrera activa retorna la cohorte con estado Activa."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )

        cohorte = await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        assert cohorte.id is not None
        assert cohorte.nombre == "MAR-2026"
        assert cohorte.carrera_id == carrera_activa.id
        assert cohorte.estado == CohorteEstado.activa
        assert cohorte.vig_hasta is None

    @pytest.mark.asyncio
    async def test_crear_en_carrera_inactiva_retorna_422(
        self, db_session, tenant, actor, carrera_inactiva
    ):
        """Crear cohorte en carrera inactiva retorna HTTP 422."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=carrera_inactiva.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body, actor_id=actor.id)

        assert exc_info.value.status_code == 422
        assert "Inactiva" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_crear_carrera_inexistente_retorna_404(self, db_session, tenant, actor):
        """Crear cohorte con carrera_id inexistente retorna HTTP 404."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=uuid.uuid4(),
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body, actor_id=actor.id)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_crear_nombre_duplicado_en_misma_carrera_retorna_409(
        self, db_session, tenant, actor, carrera_activa
    ):
        """Nombre duplicado en la misma carrera retorna HTTP 409."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="MAR-2026",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body, actor_id=actor.id)

        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_crear_registra_audit_crear(
        self, db_session, tenant, actor, carrera_activa
    ):
        """Crear una cohorte registra COHORTE_CREAR en audit_log."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="AUDIT-COH",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "COHORTE_CREAR",
                AuditLog.actor_id == actor.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None


# ---------------------------------------------------------------------------
# Tests: Actualizar cohorte
# ---------------------------------------------------------------------------


class TestCohorteServiceActualizar:
    """Validar lógica de negocio de CohorteService.actualizar()."""

    @pytest.mark.asyncio
    async def test_actualizar_nombre_duplicado_retorna_409(
        self, db_session, tenant, actor, carrera_activa
    ):
        """Cambiar nombre a uno ya existente en la misma carrera retorna 409."""
        service = CohorteService(db_session, tenant.id)

        body1 = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="COH-A",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        body2 = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="COH-B",
            anio=2026,
            vig_desde=date(2026, 4, 1),
        )
        c1 = await service.crear(body1, actor_id=actor.id)
        await service.crear(body2, actor_id=actor.id)
        await db_session.flush()

        with pytest.raises(HTTPException) as exc_info:
            await service.actualizar(
                c1.id, CohorteUpdate(nombre="COH-B"), actor_id=actor.id
            )
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_actualizar_registra_audit_modificar(
        self, db_session, tenant, actor, carrera_activa
    ):
        """Actualizar una cohorte registra COHORTE_MODIFICAR en audit_log."""
        service = CohorteService(db_session, tenant.id)
        body = CohorteCreate(
            carrera_id=carrera_activa.id,
            nombre="MOD-COH",
            anio=2026,
            vig_desde=date(2026, 3, 1),
        )
        cohorte = await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        await service.actualizar(
            cohorte.id, CohorteUpdate(anio=2027), actor_id=actor.id
        )
        await db_session.flush()

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "COHORTE_MODIFICAR",
                AuditLog.actor_id == actor.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None
