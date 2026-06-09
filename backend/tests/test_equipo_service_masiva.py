"""
tests/test_equipo_service_masiva.py — TDD tests para EquipoService.asignar_masiva (C-08, Task 9.1).

Strict TDD:
  RED:  masiva crea N asignaciones para N usuario_ids válidos
  GREEN: implementar
  TRIANGULATE:
    - si un usuario_id no existe en el tenant → HTTPException 404
    - si dos usuario_ids no existen → 404 (no creación parcial)
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.schemas.equipo import EquipoAsignacionMasivaInput
from app.services.equipo_service import EquipoService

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
        slug=f"masiva-{uuid.uuid4().hex[:8]}",
        nombre="Masiva Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def rol(db_session, tenant):
    from app.models.rol import Rol

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.flush()
    return r


async def _make_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"u-{uuid.uuid4().hex[:8]}@example.com"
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
# Tests: asignar_masiva
# ---------------------------------------------------------------------------


class TestAsignarMasiva:
    """Strict TDD cycle para EquipoService.asignar_masiva."""

    @pytest.mark.asyncio
    async def test_masiva_crea_n_asignaciones(self, db_session, tenant, rol):
        """RED → GREEN: masiva crea exactamente N asignaciones para N usuarios."""
        u1 = await _make_user(db_session, tenant)
        u2 = await _make_user(db_session, tenant)
        u3 = await _make_user(db_session, tenant)

        service = EquipoService(db_session, tenant.id)
        body = EquipoAsignacionMasivaInput(
            usuario_ids=[u1.id, u2.id, u3.id],
            rol_id=rol.id,
            desde=date.today(),
        )

        asignaciones = await service.asignar_masiva(body, actor_id=u1.id)

        assert len(asignaciones) == 3
        usuario_ids_creados = {a.usuario_id for a in asignaciones}
        assert usuario_ids_creados == {u1.id, u2.id, u3.id}

    @pytest.mark.asyncio
    async def test_masiva_un_usuario_inexistente_retorna_404(self, db_session, tenant, rol):
        """TRIANGULATE: un usuario_id inválido → 404, no se crean asignaciones."""
        u1 = await _make_user(db_session, tenant)
        inexistente = uuid.uuid4()

        service = EquipoService(db_session, tenant.id)
        body = EquipoAsignacionMasivaInput(
            usuario_ids=[u1.id, inexistente],
            rol_id=rol.id,
            desde=date.today(),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.asignar_masiva(body, actor_id=u1.id)

        assert exc_info.value.status_code == 404
        assert str(inexistente) in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_masiva_todos_inexistentes_retorna_404(self, db_session, tenant, rol):
        """TRIANGULATE: todos inválidos → 404, no parciales."""
        actor = await _make_user(db_session, tenant)
        id1, id2 = uuid.uuid4(), uuid.uuid4()

        service = EquipoService(db_session, tenant.id)
        body = EquipoAsignacionMasivaInput(
            usuario_ids=[id1, id2],
            rol_id=rol.id,
            desde=date.today(),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.asignar_masiva(body, actor_id=actor.id)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_masiva_usuarios_de_otro_tenant_retorna_404(self, db_session, tenant, rol):
        """TRIANGULATE: tenant isolation — usuarios de otro tenant no son encontrados."""
        from app.models.tenant import Tenant, TenantEstado

        otro_tenant = Tenant(
            slug=f"otro-{uuid.uuid4().hex[:8]}",
            nombre="Otro Tenant",
            estado=TenantEstado.activo,
        )
        db_session.add(otro_tenant)
        await db_session.flush()

        u_otro = await _make_user(db_session, otro_tenant)
        actor = await _make_user(db_session, tenant)

        service = EquipoService(db_session, tenant.id)
        body = EquipoAsignacionMasivaInput(
            usuario_ids=[u_otro.id],
            rol_id=rol.id,
            desde=date.today(),
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.asignar_masiva(body, actor_id=actor.id)

        assert exc_info.value.status_code == 404
