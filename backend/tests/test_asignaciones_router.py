"""
tests/test_asignaciones_router.py — E2E tests para router /api/v1/asignaciones (C-07, Task 9.9).

Valida:
  - POST /  → 201 (crear exitoso)
  - POST /  → 404 (usuario inexistente)
  - GET /   → 200 (listar)
  - GET /{id} → 200 (obtener)
  - PATCH /{id} → 200 (actualizar hasta)
  - Sin permiso → 403

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date, timedelta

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
        slug=f"rtr-asig-{uuid.uuid4().hex[:8]}",
        nombre="Asignaciones Router Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def rol(db_session, tenant):
    from app.models.rol import Rol

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.commit()
    return r


async def _make_admin_user(db_session, tenant):
    """Crea un usuario con permiso equipos:asignar."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-asig-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    p = await perm_repo.get_by_nombre("equipos:asignar")
    if p is None:
        p = Permiso(nombre="equipos:asignar")
        db_session.add(p)
        await db_session.flush()

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ADMIN_ASIG_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()
    return u


async def _make_target_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"target-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


async def _make_regular_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noauth-asig-{uuid.uuid4().hex[:8]}@example.com"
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
# Tests: POST /api/v1/asignaciones/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_asignacion_exitosa(db_session, tenant, rol, http_client):
    admin = await _make_admin_user(db_session, tenant)
    target = await _make_target_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/asignaciones/",
        json={
            "usuario_id": str(target.id),
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["usuario_id"] == str(target.id)
    assert data["estado_vigencia"] == "vigente"


@pytest.mark.asyncio
async def test_crear_asignacion_usuario_inexistente_retorna_404(db_session, tenant, rol, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/asignaciones/",
        json={
            "usuario_id": str(uuid.uuid4()),
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_crear_asignacion_sin_permiso_retorna_403(db_session, tenant, rol, http_client):
    regular = await _make_regular_user(db_session, tenant)
    target = await _make_target_user(db_session, tenant)
    headers = _headers(regular.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/asignaciones/",
        json={
            "usuario_id": str(target.id),
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: GET /api/v1/asignaciones/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_asignaciones_retorna_200(db_session, tenant, rol, http_client):
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.get("/api/v1/asignaciones/", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ---------------------------------------------------------------------------
# Tests: GET /api/v1/asignaciones/{id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_obtener_asignacion_retorna_200(db_session, tenant, rol, http_client):
    admin = await _make_admin_user(db_session, tenant)
    target = await _make_target_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_crear = await http_client.post(
        "/api/v1/asignaciones/",
        json={
            "usuario_id": str(target.id),
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )
    asig_id = resp_crear.json()["id"]

    resp = await http_client.get(f"/api/v1/asignaciones/{asig_id}", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["id"] == asig_id


# ---------------------------------------------------------------------------
# Tests: PATCH /api/v1/asignaciones/{id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_actualizar_asignacion_hasta(db_session, tenant, rol, http_client):
    admin = await _make_admin_user(db_session, tenant)
    target = await _make_target_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_crear = await http_client.post(
        "/api/v1/asignaciones/",
        json={
            "usuario_id": str(target.id),
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )
    asig_id = resp_crear.json()["id"]
    nueva_hasta = str(date.today() + timedelta(days=30))

    resp = await http_client.patch(
        f"/api/v1/asignaciones/{asig_id}",
        json={"hasta": nueva_hasta},
        headers=headers,
    )

    assert resp.status_code == 200
    assert resp.json()["hasta"] == nueva_hasta
