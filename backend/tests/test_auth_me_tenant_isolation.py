"""
tests/test_auth_me_tenant_isolation.py — TDD tests for Fix 4: tenant isolation in get_me_profile() (fix-tenant-isolation-gaps).

The query to UsuarioRol in auth_service.get_me_profile() previously had no tenant
filter. A user who belongs to multiple tenants (or whose user_id was reused across
tenants) could see roles from other tenants in the /api/auth/me response.

After the fix, only roles belonging to the user's active tenant appear.

Scenarios:
  4.2 RED: user with UsuarioRol entries for two tenants → /me only returns roles for their tenant
  4.4 TRIANGULATE: user with no UsuarioRol in their tenant → roles: []
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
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


def _make_app(test_engine):
    from fastapi import FastAPI
    from app.core.database import get_db
    from app.main import create_app

    application = create_app()

    async def override_db():
        factory = async_sessionmaker(
            bind=test_engine, class_=AsyncSession,
            expire_on_commit=False, autoflush=False, autocommit=False,
        )
        async with factory() as session:
            yield session

    application.dependency_overrides[get_db] = override_db
    return application


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token
    return create_access_token(str(user_id), str(tenant_id), roles=[])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _setup_session(test_engine):
    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession,
        expire_on_commit=False, autoflush=False, autocommit=False,
    )
    return factory


async def _make_tenant(session, slug_prefix: str = "auth-me"):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"{slug_prefix}-{uuid.uuid4().hex[:8]}",
        nombre="Auth Me Test",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def _make_usuario(session, tenant_id: uuid.UUID):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario, UsuarioEstado

    email = f"me-iso-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario()
    u.tenant_id = tenant_id
    u.email = email
    u.email_lookup_hash = compute_email_lookup_hash(email)
    u.password_hash = hash_password("P@ss1!")
    u.estado = UsuarioEstado.activo
    session.add(u)
    await session.flush()
    return u


async def _make_rol(session, tenant_id: uuid.UUID, nombre: str):
    from app.models.rol import Rol

    r = Rol()
    r.tenant_id = tenant_id
    r.nombre = nombre
    session.add(r)
    await session.flush()
    return r


async def _asignar_rol_direct(session, usuario_id: uuid.UUID, rol_id: uuid.UUID, tenant_id: uuid.UUID):
    """Directly insert UsuarioRol + Asignacion (bypasses the repo to set up cross-tenant scenario)."""
    from app.models.usuario_rol import UsuarioRol
    from app.models.asignacion import Asignacion

    ur = UsuarioRol()
    ur.usuario_id = usuario_id
    ur.rol_id = rol_id
    session.add(ur)

    a = Asignacion()
    a.tenant_id = tenant_id
    a.usuario_id = usuario_id
    a.rol_id = rol_id
    a.desde = date.today()
    a.comisiones = []
    session.add(a)

    await session.flush()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_me_no_retorna_roles_de_otros_tenants(test_engine):
    """
    4.2 RED: get_me_profile() must NOT return roles from other tenants.

    Setup:
      - User belongs to tenant A
      - Rol_A in tenant A, assigned to user
      - Rol_B in tenant B, also assigned (via UsuarioRol) to the same user
    Expected: /me only returns Rol_A (tenant A), not Rol_B (tenant B).
    """
    factory = await _setup_session(test_engine)
    async with factory() as session:
        tenant_a = await _make_tenant(session, "me-a")
        tenant_b = await _make_tenant(session, "me-b")

        user = await _make_usuario(session, tenant_a.id)
        rol_a = await _make_rol(session, tenant_a.id, "ROL_A_TENANT_A")
        rol_b = await _make_rol(session, tenant_b.id, "ROL_B_TENANT_B")

        # Assign both roles directly (cross-tenant scenario)
        await _asignar_rol_direct(session, user.id, rol_a.id, tenant_a.id)
        await _asignar_rol_direct(session, user.id, rol_b.id, tenant_b.id)

        await session.commit()
        user_id = user.id
        tenant_a_id = tenant_a.id
        rol_a_nombre = rol_a.nombre
        rol_b_nombre = rol_b.nombre

    app = _make_app(test_engine)
    token = _token(user_id, tenant_a_id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    roles = data["roles"]

    assert rol_a_nombre in roles, f"Expected rol from tenant A ({rol_a_nombre}) to be present"
    assert rol_b_nombre not in roles, (
        f"Role from tenant B ({rol_b_nombre}) must NOT appear in /me for tenant A session"
    )


@pytest.mark.asyncio
async def test_get_me_retorna_roles_vacios_cuando_sin_roles_en_tenant(test_engine):
    """
    4.4 TRIANGULATE: /me returns empty roles when user has no UsuarioRol in the active tenant.
    """
    factory = await _setup_session(test_engine)
    async with factory() as session:
        tenant = await _make_tenant(session, "me-empty")
        user = await _make_usuario(session, tenant.id)
        await session.commit()
        user_id = user.id
        tenant_id = tenant.id

    app = _make_app(test_engine)
    token = _token(user_id, tenant_id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["roles"] == [], f"Expected empty roles, got {data['roles']}"
    assert data["permissions"] == [], f"Expected empty permissions, got {data['permissions']}"
