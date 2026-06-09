"""
tests/test_carreras_router.py — E2E tests para router Carreras (C-06, Task 9.1).

Valida:
  - POST / → 201 (crear exitoso)
  - POST / → 409 (código duplicado)
  - GET /, GET /{id} → 200
  - PATCH /{id} → 200 (desactivar)
  - Sin permiso → 403
  - Aislamiento multi-tenant en listado

Strict TDD: RED → GREEN → TRIANGULATE.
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
        slug=f"rtr-carr-{uuid.uuid4().hex[:8]}",
        nombre="Carreras Router Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"rtr-carr-b-{uuid.uuid4().hex[:8]}",
        nombre="Carreras Router Test B",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


async def _make_admin_user(db_session, tenant):
    """Crea un usuario con permiso estructura:gestionar."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.rol_repo import RolRepository
    from app.repositories.permiso_repo import PermisoRepository

    email = f"admin-carr-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    # Obtener o crear el permiso estructura:gestionar
    perm_repo = PermisoRepository(db_session)
    p = await perm_repo.get_by_nombre("estructura:gestionar")
    if p is None:
        p = Permiso()
        p.nombre = "estructura:gestionar"
        db_session.add(p)
        await db_session.flush()

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create(f"ADMIN_CARR_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()
    return u


async def _make_regular_user(db_session, tenant):
    """Crea un usuario sin ningún permiso."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noauth-carr-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token

    return create_access_token(str(user_id), str(tenant_id), roles=[])


def _headers(user_id: uuid.UUID, tenant_id: uuid.UUID) -> dict:
    return {"Authorization": f"Bearer {_token(user_id, tenant_id)}"}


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
# Tests: Crear carrera
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_carrera_exitoso(db_session, tenant, http_client):
    """POST / con datos válidos retorna 201 y la carrera creada."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "TUPAD", "nombre": "Tecnicatura en Programación"},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["codigo"] == "TUPAD"
    assert data["estado"] == "Activa"
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_crear_carrera_codigo_duplicado_retorna_409(db_session, tenant, http_client):
    """POST / con código duplicado en el mismo tenant retorna 409."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "DUP_RTR", "nombre": "Primera"},
        headers=headers,
    )
    resp = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "DUP_RTR", "nombre": "Segunda"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_crear_carrera_sin_permiso_retorna_403(db_session, tenant, http_client):
    """POST / sin permiso estructura:gestionar retorna 403."""
    regular = await _make_regular_user(db_session, tenant)
    headers = _headers(regular.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "NOPERM", "nombre": "Sin Permiso"},
        headers=headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: Listar carreras
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_carreras_aislamiento_multi_tenant(
    db_session, tenant, tenant_b, http_client
):
    """GET / del tenant A no incluye las carreras del tenant B."""
    admin_a = await _make_admin_user(db_session, tenant)
    admin_b = await _make_admin_user(db_session, tenant_b)

    # Crear carrera en tenant B
    headers_b = _headers(admin_b.id, tenant_b.id)
    await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "SOLO_B_RTR", "nombre": "Solo en Tenant B"},
        headers=headers_b,
    )

    # Listar desde tenant A
    headers_a = _headers(admin_a.id, tenant.id)
    resp = await http_client.get("/api/v1/admin/carreras/", headers=headers_a)

    assert resp.status_code == 200
    codigos = [c["codigo"] for c in resp.json()]
    assert "SOLO_B_RTR" not in codigos


@pytest.mark.asyncio
async def test_listar_carreras_filtro_por_estado(db_session, tenant, http_client):
    """GET /?estado=Activa devuelve solo las carreras activas."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    # Crear dos carreras
    await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "ACTIVA_F", "nombre": "Activa"},
        headers=headers,
    )
    resp_cr = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "INACT_F", "nombre": "Para Inactivar"},
        headers=headers,
    )
    carrera_id = resp_cr.json()["id"]

    # Desactivar una
    await http_client.patch(
        f"/api/v1/admin/carreras/{carrera_id}",
        json={"estado": "Inactiva"},
        headers=headers,
    )

    # Listar solo activas
    resp = await http_client.get(
        "/api/v1/admin/carreras/?estado=Activa", headers=headers
    )
    assert resp.status_code == 200
    codigos = [c["codigo"] for c in resp.json()]
    assert "ACTIVA_F" in codigos
    assert "INACT_F" not in codigos


# ---------------------------------------------------------------------------
# Tests: Obtener y actualizar carrera
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_obtener_carrera_por_id(db_session, tenant, http_client):
    """GET /{id} retorna la carrera correspondiente."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_cr = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "GET_BY_ID", "nombre": "Get By Id Test"},
        headers=headers,
    )
    carrera_id = resp_cr.json()["id"]

    resp = await http_client.get(
        f"/api/v1/admin/carreras/{carrera_id}", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == carrera_id


@pytest.mark.asyncio
async def test_desactivar_carrera(db_session, tenant, http_client):
    """PATCH /{id} con estado=Inactiva retorna 200 y la carrera inactiva."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_cr = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "DEACT_RTR", "nombre": "Para Desactivar"},
        headers=headers,
    )
    carrera_id = resp_cr.json()["id"]

    resp = await http_client.patch(
        f"/api/v1/admin/carreras/{carrera_id}",
        json={"estado": "Inactiva"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["estado"] == "Inactiva"
