"""
tests/test_auth_me.py — TDD tests for GET /api/auth/me endpoint (C-21).

RED: fails until /me endpoint is implemented.
GREEN: endpoint returns user profile + permissions.
TRIANGULATE: user with no roles, user with roles and permissions.

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Table creation fixture
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    """Create all tables before each test (idempotent). Drop after."""
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_tenant(session: AsyncSession):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"me-test-{uuid.uuid4().hex[:8]}",
        nombre="Me Test Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def _create_user(session: AsyncSession, tenant_id: uuid.UUID, *, nombre: str = "Test User"):
    from app.models.usuario import Usuario, UsuarioEstado
    from app.core.security import hash_password, compute_email_lookup_hash

    email = f"me-{uuid.uuid4().hex[:8]}@test.com"
    u = Usuario()
    u.tenant_id = tenant_id
    u.email = email
    u.email_lookup_hash = compute_email_lookup_hash(email)
    u.password_hash = hash_password("password123!")
    u.nombre = nombre
    u.estado = UsuarioEstado.activo
    session.add(u)
    await session.flush()
    return u, email


async def _create_access_token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token

    return create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=[],
    )


async def _get_session(test_engine):
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    return factory


# ---------------------------------------------------------------------------
# Tests — RED → GREEN → TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_me_returns_profile_no_roles(async_client: AsyncClient, test_engine):
    """
    RED: GET /api/auth/me → 200 with user profile when user has no roles.
    GREEN: endpoint returns id, email, nombre, empty roles, empty permissions.
    """
    factory = await _get_session(test_engine)
    async with factory() as session:
        tenant = await _create_tenant(session)
        user, email = await _create_user(session, tenant.id, nombre="Alice")
        await session.commit()

    token = await _create_access_token(user.id, tenant.id)
    response = await async_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user.id)
    assert data["email"] == email
    assert data["nombre"] == "Alice"
    assert data["roles"] == []
    assert data["permissions"] == []


@pytest.mark.asyncio
async def test_me_requires_auth(async_client: AsyncClient):
    """
    TRIANGULATE: GET /api/auth/me without Authorization header → 401.
    """
    response = await async_client.get("/api/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_permissions_when_user_has_role(
    async_client: AsyncClient, test_engine
):
    """
    TRIANGULATE: user with a role that has permissions → permissions appear in response.
    """
    from datetime import date

    factory = await _get_session(test_engine)
    async with factory() as session:
        tenant = await _create_tenant(session)
        user, email = await _create_user(session, tenant.id, nombre="Bob")

        # Create a permiso
        from app.models.permiso import Permiso

        p = Permiso()
        p.nombre = "alumnos:ver"
        p.descripcion = "Ver alumnos"
        session.add(p)
        await session.flush()

        # Create a rol with that permiso
        from app.models.rol import Rol, RolPermiso

        r = Rol()
        r.tenant_id = tenant.id
        r.nombre = "docente"
        session.add(r)
        await session.flush()

        rp = RolPermiso()
        rp.rol_id = r.id
        rp.permiso_id = p.id
        session.add(rp)
        await session.flush()

        # Assign rol to user via UsuarioRol + Asignacion (needed for get_permisos_efectivos)
        from app.models.usuario_rol import UsuarioRol

        ur = UsuarioRol()
        ur.usuario_id = user.id
        ur.rol_id = r.id
        session.add(ur)
        await session.flush()

        from app.models.asignacion import Asignacion

        a = Asignacion()
        a.tenant_id = tenant.id
        a.usuario_id = user.id
        a.rol_id = r.id
        a.desde = date.today()
        a.comisiones = []
        session.add(a)

        await session.commit()

    token = await _create_access_token(user.id, tenant.id)
    response = await async_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user.id)
    assert "alumnos:ver" in data["permissions"]
    assert "docente" in data["roles"]
