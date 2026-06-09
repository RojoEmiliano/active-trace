"""
tests/test_materias_router.py — E2E tests para router Materias (C-06, Task 9.3).

Valida:
  - POST / → 201 (crear exitoso)
  - POST / → 409 (código duplicado)
  - PATCH /{id} → 200 (desactivar)
  - GET / ?estado=Activa → filtrado
  - Sin permiso → 403
  - Aislamiento multi-tenant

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
        slug=f"rtr-mat-{uuid.uuid4().hex[:8]}",
        nombre="Materias Router Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"rtr-mat-b-{uuid.uuid4().hex[:8]}",
        nombre="Materias Router Test B",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


async def _make_admin_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-mat-{uuid.uuid4().hex[:8]}@example.com"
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
    rol = await repo.create(f"ADMIN_MAT_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()
    return u


async def _make_regular_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noauth-mat-{uuid.uuid4().hex[:8]}@example.com"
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
# Tests: Crear materia
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_materia_exitoso(db_session, tenant, http_client):
    """POST / con datos válidos retorna 201 y la materia creada."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "PROG_I", "nombre": "Programación I"},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["codigo"] == "PROG_I"
    assert data["nombre"] == "Programación I"
    assert data["estado"] == "Activa"
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_crear_materia_codigo_duplicado_retorna_409(db_session, tenant, http_client):
    """POST / con código duplicado en el mismo tenant retorna 409."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "DUP_MAT_RTR", "nombre": "Primera"},
        headers=headers,
    )
    resp = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "DUP_MAT_RTR", "nombre": "Segunda"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_crear_materia_sin_permiso_retorna_403(db_session, tenant, http_client):
    """POST / sin permiso estructura:gestionar retorna 403."""
    regular = await _make_regular_user(db_session, tenant)
    headers = _headers(regular.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "NOPERM", "nombre": "Sin Permiso"},
        headers=headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: Listar materias
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_materias_filtro_por_estado(db_session, tenant, http_client):
    """GET /?estado=Activa devuelve solo las activas."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "ACTIVA_M", "nombre": "Activa"},
        headers=headers,
    )
    resp_cr = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "INACT_M", "nombre": "Para Inactivar"},
        headers=headers,
    )
    materia_id = resp_cr.json()["id"]

    # Desactivar
    await http_client.patch(
        f"/api/v1/admin/materias/{materia_id}",
        json={"estado": "Inactiva"},
        headers=headers,
    )

    resp = await http_client.get(
        "/api/v1/admin/materias/?estado=Activa", headers=headers
    )
    assert resp.status_code == 200
    codigos = [m["codigo"] for m in resp.json()]
    assert "ACTIVA_M" in codigos
    assert "INACT_M" not in codigos


@pytest.mark.asyncio
async def test_listar_materias_aislamiento_multi_tenant(
    db_session, tenant, tenant_b, http_client
):
    """GET / del tenant A no incluye las materias del tenant B."""
    admin_a = await _make_admin_user(db_session, tenant)
    admin_b = await _make_admin_user(db_session, tenant_b)

    headers_b = _headers(admin_b.id, tenant_b.id)
    await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "SOLO_B_MAT", "nombre": "Solo en B"},
        headers=headers_b,
    )

    headers_a = _headers(admin_a.id, tenant.id)
    resp = await http_client.get("/api/v1/admin/materias/", headers=headers_a)
    assert resp.status_code == 200
    codigos = [m["codigo"] for m in resp.json()]
    assert "SOLO_B_MAT" not in codigos


# ---------------------------------------------------------------------------
# Tests: Desactivar materia
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_desactivar_materia(db_session, tenant, http_client):
    """PATCH /{id} con estado=Inactiva retorna 200 y la materia inactiva."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_cr = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "DEACT_MAT", "nombre": "Para Desactivar"},
        headers=headers,
    )
    materia_id = resp_cr.json()["id"]

    resp = await http_client.patch(
        f"/api/v1/admin/materias/{materia_id}",
        json={"estado": "Inactiva"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["estado"] == "Inactiva"


@pytest.mark.asyncio
async def test_obtener_materia_por_id(db_session, tenant, http_client):
    """GET /{id} retorna la materia correspondiente."""
    admin = await _make_admin_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp_cr = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "GET_MAT_ID", "nombre": "Get Mat Test"},
        headers=headers,
    )
    materia_id = resp_cr.json()["id"]

    resp = await http_client.get(
        f"/api/v1/admin/materias/{materia_id}", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == materia_id


@pytest.mark.asyncio
async def test_codigo_duplicado_distinto_tenant_es_valido(
    db_session, tenant, tenant_b, http_client
):
    """El mismo código en tenants distintos retorna 201 en ambos casos."""
    admin_a = await _make_admin_user(db_session, tenant)
    admin_b = await _make_admin_user(db_session, tenant_b)

    resp_a = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "COMMON_MAT", "nombre": "En A"},
        headers=_headers(admin_a.id, tenant.id),
    )
    resp_b = await http_client.post(
        "/api/v1/admin/materias/",
        json={"codigo": "COMMON_MAT", "nombre": "En B"},
        headers=_headers(admin_b.id, tenant_b.id),
    )
    assert resp_a.status_code == 201
    assert resp_b.status_code == 201
    assert resp_a.json()["id"] != resp_b.json()["id"]
