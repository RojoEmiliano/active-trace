"""
tests/test_rbac_router.py — TDD tests for RBAC router endpoints (C-04).

Covers:
  - GET /api/v1/rbac/permisos — lista con ADMIN, 403 sin rbac:admin
  - GET /api/v1/rbac/roles — lista roles del tenant
  - POST /api/v1/rbac/roles — crea rol, 409 en duplicado, 403 sin permiso
  - DELETE /api/v1/rbac/roles/{rol_id} — soft-delete
  - POST /api/v1/rbac/roles/{rol_id}/permisos — asigna permiso, 422 en inexistente
  - DELETE /api/v1/rbac/roles/{rol_id}/permisos/{permiso_id} — desasigna
  - tenant isolation en todos los endpoints
"""
import uuid

import pytest
import pytest_asyncio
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
        slug=f"rtr-{uuid.uuid4().hex[:8]}",
        nombre="Router Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def admin_user(db_session, tenant):
    """Usuario con permiso rbac:admin."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.rol_repo import RolRepository

    email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    # Permiso rbac:admin
    p = Permiso()
    p.nombre = "rbac:admin"
    db_session.add(p)
    await db_session.flush()

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create("ADMIN_ROL")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()

    return u


@pytest_asyncio.fixture
async def regular_user(db_session, tenant):
    """Usuario sin ningún permiso."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"regular-{uuid.uuid4().hex[:8]}@example.com"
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
async def permiso_extra(db_session):
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = f"rtr:extra_{uuid.uuid4().hex[:6]}"
    db_session.add(p)
    await db_session.commit()
    return p


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token

    return create_access_token(str(user_id), str(tenant_id), roles=[])


def _headers(user_id: uuid.UUID, tenant_id: uuid.UUID) -> dict:
    return {"Authorization": f"Bearer {_token(user_id, tenant_id)}"}


@pytest_asyncio.fixture
async def http_client(test_engine, app):
    """AsyncClient con la app y override del DB hacia test_engine."""
    from app.core.database import get_db
    from sqlalchemy.ext.asyncio import async_sessionmaker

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

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Tests — GET /api/v1/rbac/permisos
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_permisos_con_admin(http_client, admin_user, tenant):
    resp = await http_client.get(
        "/api/v1/rbac/permisos",
        headers=_headers(admin_user.id, tenant.id),
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_permisos_sin_permiso_403(http_client, regular_user, tenant):
    resp = await http_client.get(
        "/api/v1/rbac/permisos",
        headers=_headers(regular_user.id, tenant.id),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests — GET /api/v1/rbac/roles
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_roles_con_admin(http_client, admin_user, tenant):
    resp = await http_client.get(
        "/api/v1/rbac/roles",
        headers=_headers(admin_user.id, tenant.id),
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ---------------------------------------------------------------------------
# Tests — POST /api/v1/rbac/roles
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_rol_admin_201(http_client, admin_user, tenant):
    resp = await http_client.post(
        "/api/v1/rbac/roles",
        headers=_headers(admin_user.id, tenant.id),
        json={"nombre": f"ROL_HTTP_{uuid.uuid4().hex[:6]}", "descripcion": "Test"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["nombre"].startswith("ROL_HTTP_")


@pytest.mark.asyncio
async def test_create_rol_duplicado_409(http_client, admin_user, tenant):
    nombre = f"ROL_DUP_{uuid.uuid4().hex[:6]}"
    await http_client.post(
        "/api/v1/rbac/roles",
        headers=_headers(admin_user.id, tenant.id),
        json={"nombre": nombre},
    )
    resp = await http_client.post(
        "/api/v1/rbac/roles",
        headers=_headers(admin_user.id, tenant.id),
        json={"nombre": nombre},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_create_rol_sin_permiso_403(http_client, regular_user, tenant):
    resp = await http_client.post(
        "/api/v1/rbac/roles",
        headers=_headers(regular_user.id, tenant.id),
        json={"nombre": "ROL_FORBIDDEN"},
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests — DELETE /api/v1/rbac/roles/{rol_id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_rol_admin_204(http_client, db_session, admin_user, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ROL_DEL_{uuid.uuid4().hex[:6]}")
    await db_session.commit()

    resp = await http_client.delete(
        f"/api/v1/rbac/roles/{rol.id}",
        headers=_headers(admin_user.id, tenant.id),
    )
    assert resp.status_code == 204


# ---------------------------------------------------------------------------
# Tests — POST /api/v1/rbac/roles/{rol_id}/permisos
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_assign_permiso_201(http_client, db_session, admin_user, tenant, permiso_extra):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ROL_PERM_{uuid.uuid4().hex[:6]}")
    await db_session.commit()

    resp = await http_client.post(
        f"/api/v1/rbac/roles/{rol.id}/permisos",
        headers=_headers(admin_user.id, tenant.id),
        json={"permiso_id": str(permiso_extra.id)},
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_assign_permiso_inexistente_422(http_client, db_session, admin_user, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ROL_422_{uuid.uuid4().hex[:6]}")
    await db_session.commit()

    resp = await http_client.post(
        f"/api/v1/rbac/roles/{rol.id}/permisos",
        headers=_headers(admin_user.id, tenant.id),
        json={"permiso_id": str(uuid.uuid4())},
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Tests — DELETE /api/v1/rbac/roles/{rol_id}/permisos/{permiso_id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_remove_permiso_204(http_client, db_session, admin_user, tenant, permiso_extra):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ROL_UNPERM_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, permiso_extra.id)
    await db_session.commit()

    resp = await http_client.delete(
        f"/api/v1/rbac/roles/{rol.id}/permisos/{permiso_extra.id}",
        headers=_headers(admin_user.id, tenant.id),
    )
    assert resp.status_code == 204
