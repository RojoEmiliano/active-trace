"""
tests/test_usuarios_router.py — E2E tests para router /api/v1/admin/usuarios (C-07, Task 9.8).

Valida:
  - POST /   → 201 (crear exitoso)
  - POST /   → 409 (email duplicado)
  - GET /    → 200 (listar)
  - GET /{id} → 200 (obtener)
  - PATCH /{id} → 200 (actualizar)
  - Sin permiso → 403

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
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
        slug=f"rtr-usr-{uuid.uuid4().hex[:8]}",
        nombre="Usuarios Router Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


async def _make_admin_user(db_session, tenant):
    """Crea un usuario con permiso usuarios:gestionar."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-usr-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    p = await perm_repo.get_by_nombre("usuarios:gestionar")
    if p is None:
        p = Permiso(nombre="usuarios:gestionar")
        db_session.add(p)
        await db_session.flush()

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ADMIN_USR_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()
    return u


async def _make_regular_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noauth-usr-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


def _headers(user_id: uuid.UUID, tenant_id: uuid.UUID) -> dict:
    from app.core.security import create_access_token

    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def http_client(test_engine, app):
    from app.core.database import get_db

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
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Tests: POST /api/v1/admin/usuarios/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_usuario_exitoso(db_session, tenant, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/usuarios/",
        json={
            "email": f"nuevo-{uuid.uuid4().hex[:8]}@example.com",
            "password": "Pass!1234",
            "nombre": "Juan",
            "apellidos": "Doe",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["nombre"] == "Juan"
    assert data["estado"] == "Activo"


@pytest.mark.asyncio
async def test_crear_usuario_email_duplicado_retorna_409(db_session, tenant, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)
    email = f"dup-rtr-{uuid.uuid4().hex[:8]}@example.com"

    await http_client.post(
        "/api/v1/admin/usuarios/",
        json={"email": email, "password": "Pass!"},
        headers=headers,
    )
    resp = await http_client.post(
        "/api/v1/admin/usuarios/",
        json={"email": email, "password": "Pass!"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_crear_usuario_sin_permiso_retorna_403(db_session, tenant, http_client):
    regular = await _make_regular_user(db_session, tenant)
    headers = _headers(regular.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/usuarios/",
        json={"email": f"x-{uuid.uuid4().hex[:8]}@example.com", "password": "Pass!"},
        headers=headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: GET /api/v1/admin/usuarios/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_usuarios_retorna_200(db_session, tenant, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.get("/api/v1/admin/usuarios/", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ---------------------------------------------------------------------------
# Tests: GET /api/v1/admin/usuarios/{id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_obtener_usuario_retorna_200(db_session, tenant, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    # Crear un usuario vía endpoint
    resp_crear = await http_client.post(
        "/api/v1/admin/usuarios/",
        json={"email": f"obt-{uuid.uuid4().hex[:8]}@example.com", "password": "Pass!"},
        headers=headers,
    )
    usuario_id = resp_crear.json()["id"]

    resp = await http_client.get(f"/api/v1/admin/usuarios/{usuario_id}", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["id"] == usuario_id


# ---------------------------------------------------------------------------
# Tests: PATCH /api/v1/admin/usuarios/{id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_actualizar_usuario_retorna_200(db_session, tenant, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_crear = await http_client.post(
        "/api/v1/admin/usuarios/",
        json={"email": f"patch-{uuid.uuid4().hex[:8]}@example.com", "password": "Pass!"},
        headers=headers,
    )
    usuario_id = resp_crear.json()["id"]

    resp = await http_client.patch(
        f"/api/v1/admin/usuarios/{usuario_id}",
        json={"nombre": "Actualizado"},
        headers=headers,
    )

    assert resp.status_code == 200
    assert resp.json()["nombre"] == "Actualizado"
