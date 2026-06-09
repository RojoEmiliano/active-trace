"""
tests/test_asignacion_service.py — TDD tests para AsignacionService (C-07, Task 9.7).

Valida:
  - crear: 404 si usuario no existe
  - crear: 404 si rol no existe
  - crear: persiste con datos correctos y audita ASIGNACION_CREAR
  - actualizar: modifica hasta y comisiones
  - obtener: 404 si no existe

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit_log import AuditLog
from app.schemas.asignacion import AsignacionCreate, AsignacionUpdate
from app.services.asignacion_service import AsignacionService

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
        slug=f"svc-asig-{uuid.uuid4().hex[:8]}",
        nombre="AsignacionService Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"asig-svc-u-{uuid.uuid4().hex[:8]}@example.com"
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
async def rol(db_session, tenant):
    from app.models.rol import Rol

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.flush()
    return r


# ---------------------------------------------------------------------------
# Tests: crear
# ---------------------------------------------------------------------------


class TestCrear:
    """Validar AsignacionService.crear."""

    @pytest.mark.asyncio
    async def test_crear_exitoso(self, db_session, tenant, usuario, rol):
        service = AsignacionService(db_session, tenant.id)
        body = AsignacionCreate(
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
        )

        asignacion = await service.crear(body, actor_id=usuario.id)

        assert asignacion.id is not None
        assert asignacion.usuario_id == usuario.id
        assert asignacion.rol_id == rol.id

    @pytest.mark.asyncio
    async def test_crear_audita_asignacion_crear(self, db_session, tenant, usuario, rol):
        service = AsignacionService(db_session, tenant.id)
        body = AsignacionCreate(
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
        )

        await service.crear(body, actor_id=usuario.id)

        result = await db_session.execute(
            select(AuditLog).where(AuditLog.accion == "ASIGNACION_CREAR")
        )
        log = result.scalar_one()
        assert str(usuario.id) in log.detalle.get("usuario_id", "")
        assert str(rol.id) in log.detalle.get("rol_id", "")

    @pytest.mark.asyncio
    async def test_crear_usuario_inexistente_retorna_404(self, db_session, tenant, rol):
        service = AsignacionService(db_session, tenant.id)
        body = AsignacionCreate(
            usuario_id=uuid.uuid4(),
            rol_id=rol.id,
            desde=date.today(),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body, actor_id=uuid.uuid4())
        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_crear_rol_inexistente_retorna_404(self, db_session, tenant, usuario):
        service = AsignacionService(db_session, tenant.id)
        body = AsignacionCreate(
            usuario_id=usuario.id,
            rol_id=uuid.uuid4(),
            desde=date.today(),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.crear(body, actor_id=usuario.id)
        assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Tests: obtener
# ---------------------------------------------------------------------------


class TestObtener:
    """Validar AsignacionService.obtener."""

    @pytest.mark.asyncio
    async def test_obtener_inexistente_retorna_404(self, db_session, tenant):
        service = AsignacionService(db_session, tenant.id)

        with pytest.raises(HTTPException) as exc_info:
            await service.obtener(uuid.uuid4())
        assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Tests: actualizar
# ---------------------------------------------------------------------------


class TestActualizar:
    """Validar AsignacionService.actualizar."""

    @pytest.mark.asyncio
    async def test_actualizar_hasta(self, db_session, tenant, usuario, rol):
        service = AsignacionService(db_session, tenant.id)
        creada = await service.crear(
            AsignacionCreate(usuario_id=usuario.id, rol_id=rol.id, desde=date.today()),
            actor_id=usuario.id,
        )
        nueva_hasta = date.today() + timedelta(days=30)

        actualizada = await service.actualizar(
            creada.id, AsignacionUpdate(hasta=nueva_hasta), actor_id=usuario.id
        )

        assert actualizada.hasta == nueva_hasta

    @pytest.mark.asyncio
    async def test_actualizar_comisiones(self, db_session, tenant, usuario, rol):
        service = AsignacionService(db_session, tenant.id)
        creada = await service.crear(
            AsignacionCreate(usuario_id=usuario.id, rol_id=rol.id, desde=date.today()),
            actor_id=usuario.id,
        )

        actualizada = await service.actualizar(
            creada.id, AsignacionUpdate(comisiones=["COM-A", "COM-B"]), actor_id=usuario.id
        )

        assert actualizada.comisiones == ["COM-A", "COM-B"]
