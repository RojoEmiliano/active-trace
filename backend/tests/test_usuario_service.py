"""
tests/test_usuario_service.py — TDD tests para UsuarioService (C-07, Task 9.6).

Valida:
  - crear: 409 si email duplicado en el tenant
  - crear: PII no aparece en detalle del audit log
  - actualizar: campos se persisten correctamente
  - obtener: 404 si no existe

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit_log import AuditLog
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate
from app.services.usuario_service import UsuarioService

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
        slug=f"svc-usr-{uuid.uuid4().hex[:8]}",
        nombre="UsuarioService Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-usr-svc-{uuid.uuid4().hex[:8]}@example.com"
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
# Tests: crear
# ---------------------------------------------------------------------------


class TestCrear:
    """Validar UsuarioService.crear."""

    @pytest.mark.asyncio
    async def test_crear_usuario_exitoso(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        body = UsuarioCreate(
            email=f"new-{uuid.uuid4().hex[:8]}@example.com",
            password="Pass!1234",
            nombre="Ana",
            apellidos="Pérez",
        )

        usuario = await service.crear(body, actor_id=actor.id)

        assert usuario.id is not None
        assert usuario.nombre == "Ana"
        assert usuario.tenant_id == tenant.id

    @pytest.mark.asyncio
    async def test_crear_email_duplicado_retorna_409(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        email = f"dup-{uuid.uuid4().hex[:8]}@example.com"
        body = UsuarioCreate(email=email, password="Pass!1234")

        await service.crear(body, actor_id=actor.id)

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(UsuarioCreate(email=email, password="OtroPass!"), actor_id=actor.id)
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_crear_no_incluye_pii_en_audit(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        body = UsuarioCreate(
            email=f"pii-{uuid.uuid4().hex[:8]}@example.com",
            password="Pass!1234",
            dni="12345678",
            cuil="20-12345678-9",
            cbu="0123456789012345678901",
            alias_cbu="mi.alias.cbu",
        )

        await service.crear(body, actor_id=actor.id)

        result = await db_session.execute(
            select(AuditLog).where(AuditLog.accion == "USUARIO_CREAR")
        )
        log = result.scalar_one()
        detalle = log.detalle or {}
        assert "dni" not in detalle
        assert "cuil" not in detalle
        assert "cbu" not in detalle
        assert "alias_cbu" not in detalle


# ---------------------------------------------------------------------------
# Tests: obtener
# ---------------------------------------------------------------------------


class TestObtener:
    """Validar UsuarioService.obtener."""

    @pytest.mark.asyncio
    async def test_obtener_existente_retorna_usuario(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        body = UsuarioCreate(
            email=f"obt-{uuid.uuid4().hex[:8]}@example.com",
            password="Pass!",
        )
        creado = await service.crear(body, actor_id=actor.id)

        obtenido = await service.obtener(creado.id)

        assert obtenido.id == creado.id

    @pytest.mark.asyncio
    async def test_obtener_inexistente_retorna_404(self, db_session, tenant):
        service = UsuarioService(db_session, tenant.id)

        with pytest.raises(HTTPException) as exc_info:
            await service.obtener(uuid.uuid4())
        assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Tests: actualizar
# ---------------------------------------------------------------------------


class TestActualizar:
    """Validar UsuarioService.actualizar."""

    @pytest.mark.asyncio
    async def test_actualizar_nombre(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        creado = await service.crear(
            UsuarioCreate(email=f"act-{uuid.uuid4().hex[:8]}@example.com", password="Pass!"),
            actor_id=actor.id,
        )

        actualizado = await service.actualizar(
            creado.id, UsuarioUpdate(nombre="Carlos"), actor_id=actor.id
        )

        assert actualizado.nombre == "Carlos"

    @pytest.mark.asyncio
    async def test_actualizar_no_incluye_pii_en_audit(self, db_session, tenant, actor):
        service = UsuarioService(db_session, tenant.id)
        creado = await service.crear(
            UsuarioCreate(email=f"pii-act-{uuid.uuid4().hex[:8]}@example.com", password="Pass!"),
            actor_id=actor.id,
        )

        await service.actualizar(
            creado.id,
            UsuarioUpdate(nombre="X", dni="99999999", cbu="111"),
            actor_id=actor.id,
        )

        result = await db_session.execute(
            select(AuditLog).where(AuditLog.accion == "USUARIO_MODIFICAR")
        )
        log = result.scalar_one()
        detalle = log.detalle or {}
        assert "dni" not in detalle
        assert "cbu" not in detalle
