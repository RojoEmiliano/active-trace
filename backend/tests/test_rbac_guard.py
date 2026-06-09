"""
tests/test_rbac_guard.py — TDD tests for require_permission Dependency (C-04).

Verifica la semántica fail-closed del guard:
  - Usuario con permiso → accede (200)
  - Usuario sin permiso → 403 (no 401)
  - Token inválido → 401 (de get_current_user, antes del guard)
  - Unión de roles: al menos uno tiene el permiso → accede
  - Sin asignación de roles → 403
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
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
        slug=f"guard-{uuid.uuid4().hex[:8]}",
        nombre="Guard Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def usuario(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"guard-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


@pytest_asyncio.fixture
async def permiso(db_session):
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = f"guard:test_{uuid.uuid4().hex[:6]}"
    db_session.add(p)
    await db_session.commit()
    return p


def _make_token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token

    return create_access_token(str(user_id), str(tenant_id), roles=[])


# ---------------------------------------------------------------------------
# Helper para crear app de test con endpoint protegido
# ---------------------------------------------------------------------------

def _make_test_app(test_engine, permiso_nombre: str) -> FastAPI:
    """Crea una FastAPI mínima con un endpoint protegido por require_permission."""
    from app.core.database import Base, get_db
    from app.core.permissions import require_permission
    from sqlalchemy.ext.asyncio import async_sessionmaker

    test_app = FastAPI()

    async def override_get_db():
        factory = async_sessionmaker(
            bind=test_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        async with factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = override_get_db

    @test_app.get("/protected")
    async def protected_endpoint(_: None = Depends(require_permission(permiso_nombre))):
        return {"ok": True}

    return test_app


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_guard_usuario_con_permiso_accede(db_session, test_engine, tenant, usuario, permiso):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create("ROL_GUARD")
    await db_session.flush()
    await repo.add_permiso(rol.id, permiso.id)
    await repo.asignar_rol(usuario.id, rol.id)
    await db_session.commit()

    token = _make_token(usuario.id, tenant.id)
    test_app = _make_test_app(test_engine, permiso.nombre)

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/protected", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_guard_usuario_sin_permiso_recibe_403(test_engine, tenant, usuario, permiso):
    token = _make_token(usuario.id, tenant.id)
    test_app = _make_test_app(test_engine, permiso.nombre)

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/protected", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_guard_token_invalido_recibe_401(test_engine, permiso):
    test_app = _make_test_app(test_engine, permiso.nombre)

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/protected", headers={"Authorization": "Bearer token-invalido"})

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_guard_sin_token_recibe_401(test_engine, permiso):
    test_app = _make_test_app(test_engine, permiso.nombre)

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/protected")

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_guard_union_roles_uno_tiene_permiso(
    db_session, test_engine, tenant, usuario, permiso
):
    from app.models.permiso import Permiso
    from app.repositories.rol_repo import RolRepository

    # Rol 1: sin el permiso requerido
    p_otro = Permiso()
    p_otro.nombre = f"guard:otro_{uuid.uuid4().hex[:6]}"
    db_session.add(p_otro)
    await db_session.flush()

    repo = RolRepository(db_session, tenant.id)
    rol1 = await repo.create("UNION_ROL1")
    rol2 = await repo.create("UNION_ROL2")
    await db_session.flush()

    await repo.add_permiso(rol1.id, p_otro.id)
    await repo.add_permiso(rol2.id, permiso.id)
    await repo.asignar_rol(usuario.id, rol1.id)
    await repo.asignar_rol(usuario.id, rol2.id)
    await db_session.commit()

    token = _make_token(usuario.id, tenant.id)
    test_app = _make_test_app(test_engine, permiso.nombre)

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/protected", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200
