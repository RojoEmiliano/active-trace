"""
tests/test_cohortes_router.py — E2E tests para router Cohortes (C-06, Task 9.2).

Valida:
  - POST / → 201 (crear exitoso)
  - POST / → 422 (carrera inactiva)
  - POST / → 409 (nombre duplicado en misma carrera)
  - POST / → 201 (mismo nombre en carrera distinta)
  - POST / → 404 (carrera inexistente)
  - Sin permiso → 403

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date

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
        slug=f"rtr-coh-{uuid.uuid4().hex[:8]}",
        nombre="Cohortes Router Test",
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

    email = f"admin-coh-{uuid.uuid4().hex[:8]}@example.com"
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
    rol = await repo.create(f"ADMIN_COH_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(rol.id, p.id)
    await repo.asignar_rol(u.id, rol.id)
    await db_session.commit()
    return u


async def _make_regular_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noauth-coh-{uuid.uuid4().hex[:8]}@example.com"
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


@pytest_asyncio.fixture
async def admin_user(db_session, tenant):
    return await _make_admin_user(db_session, tenant)


@pytest_asyncio.fixture
async def carrera_activa(db_session, tenant, http_client, admin_user):
    """Carrera activa creada via API."""
    headers = _headers(admin_user.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "TUPAD_COH", "nombre": "TUPAD para Cohortes"},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()


@pytest_asyncio.fixture
async def carrera_inactiva(db_session, tenant, http_client, admin_user):
    """Carrera inactiva creada y desactivada via API."""
    headers = _headers(admin_user.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "INACT_COH", "nombre": "Inactiva para Cohortes"},
        headers=headers,
    )
    assert resp.status_code == 201
    carrera_id = resp.json()["id"]

    await http_client.patch(
        f"/api/v1/admin/carreras/{carrera_id}",
        json={"estado": "Inactiva"},
        headers=headers,
    )
    return resp.json()


# ---------------------------------------------------------------------------
# Tests: Crear cohorte
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_cohorte_exitoso(tenant, http_client, admin_user, carrera_activa):
    """POST / con datos válidos retorna 201 y la cohorte creada."""
    headers = _headers(admin_user.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/cohortes/",
        json={
            "carrera_id": carrera_activa["id"],
            "nombre": "MAR-2026",
            "anio": 2026,
            "vig_desde": "2026-03-01",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["nombre"] == "MAR-2026"
    assert data["estado"] == "Activa"
    assert data["vig_hasta"] is None


@pytest.mark.asyncio
async def test_crear_cohorte_carrera_inactiva_retorna_422(
    tenant, http_client, admin_user, carrera_inactiva
):
    """POST / en carrera inactiva retorna 422."""
    headers = _headers(admin_user.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/cohortes/",
        json={
            "carrera_id": carrera_inactiva["id"],
            "nombre": "MAR-2026",
            "anio": 2026,
            "vig_desde": "2026-03-01",
        },
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_crear_cohorte_nombre_duplicado_mismo_carrera_retorna_409(
    tenant, http_client, admin_user, carrera_activa
):
    """POST / con nombre duplicado en la misma carrera retorna 409."""
    headers = _headers(admin_user.id, tenant.id)
    payload = {
        "carrera_id": carrera_activa["id"],
        "nombre": "DUP-COH",
        "anio": 2026,
        "vig_desde": "2026-03-01",
    }
    await http_client.post("/api/v1/admin/cohortes/", json=payload, headers=headers)
    resp = await http_client.post("/api/v1/admin/cohortes/", json=payload, headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_crear_cohorte_mismo_nombre_carrera_distinta_es_valido(
    tenant, http_client, admin_user, carrera_activa
):
    """El mismo nombre de cohorte en carreras distintas retorna 201."""
    headers = _headers(admin_user.id, tenant.id)

    # Crear segunda carrera
    resp_b = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "TUPAD_B", "nombre": "Segunda Carrera"},
        headers=headers,
    )
    carrera_b_id = resp_b.json()["id"]

    # Misma cohorte en carrera A
    await http_client.post(
        "/api/v1/admin/cohortes/",
        json={"carrera_id": carrera_activa["id"], "nombre": "MAR-2026", "anio": 2026, "vig_desde": "2026-03-01"},
        headers=headers,
    )
    # Misma cohorte en carrera B — debe ser válida
    resp = await http_client.post(
        "/api/v1/admin/cohortes/",
        json={"carrera_id": carrera_b_id, "nombre": "MAR-2026", "anio": 2026, "vig_desde": "2026-03-01"},
        headers=headers,
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_crear_cohorte_carrera_inexistente_retorna_404(
    tenant, http_client, admin_user
):
    """POST / con carrera_id inexistente retorna 404."""
    headers = _headers(admin_user.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/cohortes/",
        json={
            "carrera_id": str(uuid.uuid4()),
            "nombre": "MAR-2026",
            "anio": 2026,
            "vig_desde": "2026-03-01",
        },
        headers=headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_crear_cohorte_sin_permiso_retorna_403(db_session, tenant, http_client):
    """POST / sin permiso estructura:gestionar retorna 403."""
    regular = await _make_regular_user(db_session, tenant)
    headers = _headers(regular.id, tenant.id)
    resp = await http_client.post(
        "/api/v1/admin/cohortes/",
        json={
            "carrera_id": str(uuid.uuid4()),
            "nombre": "MAR-2026",
            "anio": 2026,
            "vig_desde": "2026-03-01",
        },
        headers=headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: Listar cohortes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_cohortes_filtro_por_carrera(
    tenant, http_client, admin_user, carrera_activa
):
    """GET /?carrera_id=... devuelve solo las de esa carrera."""
    headers = _headers(admin_user.id, tenant.id)

    # Crear segunda carrera
    resp_b = await http_client.post(
        "/api/v1/admin/carreras/",
        json={"codigo": "FILT_B", "nombre": "Filtro B"},
        headers=headers,
    )
    carrera_b_id = resp_b.json()["id"]

    await http_client.post(
        "/api/v1/admin/cohortes/",
        json={"carrera_id": carrera_activa["id"], "nombre": "COH-A", "anio": 2026, "vig_desde": "2026-03-01"},
        headers=headers,
    )
    await http_client.post(
        "/api/v1/admin/cohortes/",
        json={"carrera_id": carrera_b_id, "nombre": "COH-B", "anio": 2026, "vig_desde": "2026-03-01"},
        headers=headers,
    )

    resp = await http_client.get(
        f"/api/v1/admin/cohortes/?carrera_id={carrera_activa['id']}", headers=headers
    )
    assert resp.status_code == 200
    nombres = [c["nombre"] for c in resp.json()]
    assert "COH-A" in nombres
    assert "COH-B" not in nombres
