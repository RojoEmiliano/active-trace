"""
tests/test_carrera_service.py — TDD tests para CarreraService (C-06, Task 8.4).

Valida:
  - HTTP 409 en código duplicado
  - audit CARRERA_CREAR / CARRERA_MODIFICAR llamado
  - no lanza excepciones silenciosamente

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit_log import AuditLog
from app.models.carrera import Carrera, CarreraEstado
from app.schemas.carrera import CarreraCreate, CarreraUpdate
from app.services.carrera_service import CarreraService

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
        slug=f"svc-carr-{uuid.uuid4().hex[:8]}",
        nombre="CarreraService Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


# ---------------------------------------------------------------------------
# Tests: Crear carrera
# ---------------------------------------------------------------------------


class TestCarreraServiceCrear:
    """Validar lógica de negocio de CarreraService.crear()."""

    @pytest.mark.asyncio
    async def test_crear_carrera_exitoso(self, db_session, tenant, actor):
        """Crear una carrera retorna la carrera con estado Activa."""
        service = CarreraService(db_session, tenant.id)
        body = CarreraCreate(codigo="TUPAD", nombre="Tecnicatura en Programación")

        carrera = await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        assert carrera.id is not None
        assert carrera.codigo == "TUPAD"
        assert carrera.nombre == "Tecnicatura en Programación"
        assert carrera.estado == CarreraEstado.activa
        assert carrera.tenant_id == tenant.id

    @pytest.mark.asyncio
    async def test_crear_codigo_duplicado_retorna_409(self, db_session, tenant, actor):
        """Crear con código duplicado en el mismo tenant retorna HTTP 409."""
        service = CarreraService(db_session, tenant.id)
        body = CarreraCreate(codigo="DUP_SVC", nombre="Primera")

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        body2 = CarreraCreate(codigo="DUP_SVC", nombre="Segunda")
        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body2, actor_id=actor.id)

        assert exc_info.value.status_code == 409
        assert "DUP_SVC" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_crear_registra_audit_crear(self, db_session, tenant, actor):
        """Crear una carrera registra CARRERA_CREAR en audit_log."""
        service = CarreraService(db_session, tenant.id)
        body = CarreraCreate(codigo="AUDIT_TEST", nombre="Audit Test")

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        # Verificar entrada de auditoría
        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "CARRERA_CREAR",
                AuditLog.actor_id == actor.id,
                AuditLog.tenant_id == tenant.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None

    @pytest.mark.asyncio
    async def test_mismo_codigo_distinto_tenant_es_valido(self, db_session, actor, tenant):
        """El mismo código en distintos tenants no es un duplicado."""
        from app.models.tenant import Tenant, TenantEstado

        tenant_b = Tenant(
            slug=f"svc-carr-b-{uuid.uuid4().hex[:8]}",
            nombre="Tenant B",
            estado=TenantEstado.activo,
        )
        db_session.add(tenant_b)
        await db_session.flush()

        actor_b_email = f"actor-b-{uuid.uuid4().hex[:8]}@example.com"
        from app.core.security import compute_email_lookup_hash, hash_password
        from app.models.usuario import Usuario
        actor_b = Usuario(
            email=actor_b_email,
            email_lookup_hash=compute_email_lookup_hash(actor_b_email),
            password_hash=hash_password("Pass!"),
            tenant_id=tenant_b.id,
        )
        db_session.add(actor_b)
        await db_session.flush()

        svc_a = CarreraService(db_session, tenant.id)
        svc_b = CarreraService(db_session, tenant_b.id)

        body = CarreraCreate(codigo="COMUN", nombre="Común en ambos")
        c_a = await svc_a.crear(body, actor_id=actor.id)
        c_b = await svc_b.crear(body, actor_id=actor_b.id)
        await db_session.flush()

        assert c_a.id != c_b.id


# ---------------------------------------------------------------------------
# Tests: Actualizar carrera
# ---------------------------------------------------------------------------


class TestCarreraServiceActualizar:
    """Validar lógica de negocio de CarreraService.actualizar()."""

    @pytest.mark.asyncio
    async def test_actualizar_estado_a_inactiva(self, db_session, tenant, actor):
        """Actualizar estado a Inactiva cambia el estado y registra audit."""
        service = CarreraService(db_session, tenant.id)
        body = CarreraCreate(codigo="ACT2INA", nombre="Para Desactivar")
        carrera = await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        update_body = CarreraUpdate(estado=CarreraEstado.inactiva)
        updated = await service.actualizar(carrera.id, update_body, actor_id=actor.id)
        await db_session.flush()

        assert updated.estado == CarreraEstado.inactiva

    @pytest.mark.asyncio
    async def test_actualizar_codigo_duplicado_retorna_409(self, db_session, tenant, actor):
        """Cambiar código a uno ya existente retorna 409."""
        service = CarreraService(db_session, tenant.id)
        c1 = await service.crear(CarreraCreate(codigo="C1", nombre="Carrera 1"), actor_id=actor.id)
        await service.crear(CarreraCreate(codigo="C2", nombre="Carrera 2"), actor_id=actor.id)
        await db_session.flush()

        with pytest.raises(HTTPException) as exc_info:
            await service.actualizar(
                c1.id,
                CarreraUpdate(codigo="C2"),
                actor_id=actor.id,
            )

        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_actualizar_registra_audit_modificar(self, db_session, tenant, actor):
        """Actualizar una carrera registra CARRERA_MODIFICAR en audit_log."""
        service = CarreraService(db_session, tenant.id)
        carrera = await service.crear(
            CarreraCreate(codigo="AUDIT_MOD", nombre="Audit Mod"), actor_id=actor.id
        )
        await db_session.flush()

        await service.actualizar(
            carrera.id,
            CarreraUpdate(nombre="Nombre Modificado"),
            actor_id=actor.id,
        )
        await db_session.flush()

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "CARRERA_MODIFICAR",
                AuditLog.actor_id == actor.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None

    @pytest.mark.asyncio
    async def test_actualizar_carrera_inexistente_retorna_404(self, db_session, tenant, actor):
        """Actualizar una carrera inexistente retorna HTTP 404."""
        service = CarreraService(db_session, tenant.id)
        with pytest.raises(HTTPException) as exc_info:
            await service.actualizar(
                uuid.uuid4(),
                CarreraUpdate(nombre="Nuevo"),
                actor_id=actor.id,
            )
        assert exc_info.value.status_code == 404
