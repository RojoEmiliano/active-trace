"""
tests/test_materia_service.py — TDD tests para MateriaService (C-06, Task 8.6).

Valida:
  - HTTP 409 en código duplicado
  - audit MATERIA_CREAR / MATERIA_MODIFICAR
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
from app.models.materia import Materia, MateriaEstado
from app.schemas.materia import MateriaCreate, MateriaUpdate
from app.services.materia_service import MateriaService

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
        slug=f"svc-mat-{uuid.uuid4().hex[:8]}",
        nombre="MateriaService Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-mat-{uuid.uuid4().hex[:8]}@example.com"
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
# Tests: Crear materia
# ---------------------------------------------------------------------------


class TestMateriaServiceCrear:
    """Validar lógica de negocio de MateriaService.crear()."""

    @pytest.mark.asyncio
    async def test_crear_materia_exitoso(self, db_session, tenant, actor):
        """Crear una materia retorna la materia con estado Activa."""
        service = MateriaService(db_session, tenant.id)
        body = MateriaCreate(codigo="PROG_I", nombre="Programación I")

        materia = await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        assert materia.id is not None
        assert materia.codigo == "PROG_I"
        assert materia.nombre == "Programación I"
        assert materia.estado == MateriaEstado.activa
        assert materia.tenant_id == tenant.id

    @pytest.mark.asyncio
    async def test_crear_codigo_duplicado_retorna_409(self, db_session, tenant, actor):
        """Código duplicado en el mismo tenant retorna HTTP 409."""
        service = MateriaService(db_session, tenant.id)
        body = MateriaCreate(codigo="DUP_MAT", nombre="Primera")

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        body2 = MateriaCreate(codigo="DUP_MAT", nombre="Segunda")
        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body2, actor_id=actor.id)

        assert exc_info.value.status_code == 409
        assert "DUP_MAT" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_crear_registra_audit_crear(self, db_session, tenant, actor):
        """Crear una materia registra MATERIA_CREAR en audit_log."""
        service = MateriaService(db_session, tenant.id)
        body = MateriaCreate(codigo="AUDIT_MAT", nombre="Audit Materia")

        await service.crear(body, actor_id=actor.id)
        await db_session.flush()

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "MATERIA_CREAR",
                AuditLog.actor_id == actor.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None

    @pytest.mark.asyncio
    async def test_mismo_codigo_distinto_tenant_es_valido(self, db_session, actor, tenant):
        """El mismo código en tenants distintos no es un duplicado."""
        from app.core.security import compute_email_lookup_hash, hash_password
        from app.models.tenant import Tenant, TenantEstado
        from app.models.usuario import Usuario

        tenant_b = Tenant(
            slug=f"svc-mat-b-{uuid.uuid4().hex[:8]}",
            nombre="Tenant B",
            estado=TenantEstado.activo,
        )
        db_session.add(tenant_b)
        await db_session.flush()

        actor_b_email = f"actor-b-{uuid.uuid4().hex[:8]}@example.com"
        actor_b = Usuario(
            email=actor_b_email,
            email_lookup_hash=compute_email_lookup_hash(actor_b_email),
            password_hash=hash_password("Pass!"),
            tenant_id=tenant_b.id,
        )
        db_session.add(actor_b)
        await db_session.flush()

        svc_a = MateriaService(db_session, tenant.id)
        svc_b = MateriaService(db_session, tenant_b.id)

        body = MateriaCreate(codigo="COMUN_MAT", nombre="Común")
        m_a = await svc_a.crear(body, actor_id=actor.id)
        m_b = await svc_b.crear(body, actor_id=actor_b.id)
        await db_session.flush()

        assert m_a.id != m_b.id


# ---------------------------------------------------------------------------
# Tests: Actualizar materia
# ---------------------------------------------------------------------------


class TestMateriaServiceActualizar:
    """Validar lógica de negocio de MateriaService.actualizar()."""

    @pytest.mark.asyncio
    async def test_actualizar_estado_a_inactiva(self, db_session, tenant, actor):
        """Actualizar estado a Inactiva cambia el estado."""
        service = MateriaService(db_session, tenant.id)
        materia = await service.crear(
            MateriaCreate(codigo="ACT2INA_M", nombre="Para Desactivar"), actor_id=actor.id
        )
        await db_session.flush()

        updated = await service.actualizar(
            materia.id, MateriaUpdate(estado=MateriaEstado.inactiva), actor_id=actor.id
        )
        await db_session.flush()

        assert updated.estado == MateriaEstado.inactiva

    @pytest.mark.asyncio
    async def test_actualizar_codigo_duplicado_retorna_409(self, db_session, tenant, actor):
        """Cambiar código a uno existente retorna 409."""
        service = MateriaService(db_session, tenant.id)
        m1 = await service.crear(
            MateriaCreate(codigo="M1_UNIQ", nombre="Materia 1"), actor_id=actor.id
        )
        await service.crear(
            MateriaCreate(codigo="M2_UNIQ", nombre="Materia 2"), actor_id=actor.id
        )
        await db_session.flush()

        with pytest.raises(HTTPException) as exc_info:
            await service.actualizar(
                m1.id, MateriaUpdate(codigo="M2_UNIQ"), actor_id=actor.id
            )
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_actualizar_registra_audit_modificar(self, db_session, tenant, actor):
        """Actualizar una materia registra MATERIA_MODIFICAR en audit_log."""
        service = MateriaService(db_session, tenant.id)
        materia = await service.crear(
            MateriaCreate(codigo="MOD_MAT", nombre="Antes"), actor_id=actor.id
        )
        await db_session.flush()

        await service.actualizar(
            materia.id, MateriaUpdate(nombre="Después"), actor_id=actor.id
        )
        await db_session.flush()

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.accion == "MATERIA_MODIFICAR",
                AuditLog.actor_id == actor.id,
            )
        )
        audit_entry = result.scalar_one_or_none()
        assert audit_entry is not None

    @pytest.mark.asyncio
    async def test_actualizar_materia_inexistente_retorna_404(self, db_session, tenant, actor):
        """Actualizar materia inexistente retorna HTTP 404."""
        service = MateriaService(db_session, tenant.id)
        with pytest.raises(HTTPException) as exc_info:
            await service.actualizar(
                uuid.uuid4(), MateriaUpdate(nombre="Nuevo"), actor_id=actor.id
            )
        assert exc_info.value.status_code == 404
