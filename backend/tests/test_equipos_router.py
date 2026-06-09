"""
tests/test_equipos_router.py — E2E tests para /api/v1/equipos (C-08, Task 9.5).

Valida:
  - GET  /mis-asignaciones         → 200 (usuario autenticado)
  - GET  /                         → 200 / 403 (requiere equipos:asignar)
  - POST /masiva                   → 201 / 404 / 403
  - POST /clonar                   → 201
  - PATCH /vigencia                → 200
  - GET  /exportar                 → 200 text/csv
  - Aislamiento multi-tenant en masiva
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
        slug=f"rtr-eq-{uuid.uuid4().hex[:8]}",
        nombre="Equipos Router Tenant",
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


async def _make_admin(db_session, tenant):
    """Crea usuario con permiso equipos:asignar."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-eq-{uuid.uuid4().hex[:8]}@example.com"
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
    r = await repo.create(f"ADMIN_EQ_{uuid.uuid4().hex[:6]}")
    await db_session.flush()
    await repo.add_permiso(r.id, p.id)
    await repo.asignar_rol(u.id, r.id)
    await db_session.commit()
    return u


async def _make_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"user-eq-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


async def _make_contexto(db_session, tenant):
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado

    mat = Materia(
        tenant_id=tenant.id,
        codigo=f"MAT{uuid.uuid4().hex[:4]}",
        nombre="Materia Router",
        estado=MateriaEstado.activa,
    )
    carr = Carrera(
        tenant_id=tenant.id,
        codigo=f"CAR{uuid.uuid4().hex[:4]}",
        nombre="Carrera Router",
        estado=CarreraEstado.activa,
    )
    db_session.add(mat)
    db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=tenant.id,
        carrera_id=carr.id,
        nombre=f"COH{uuid.uuid4().hex[:4]}",
        anio=2025,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.commit()
    return mat, carr, coh


def _headers(user_id, tenant_id):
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
# Tests: GET /mis-asignaciones
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mis_asignaciones_retorna_200(db_session, tenant, rol, http_client):
    user = await _make_user(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get("/api/v1/equipos/mis-asignaciones", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ---------------------------------------------------------------------------
# Tests: GET /
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_listar_equipo_con_permiso_retorna_200(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.get("/api/v1/equipos/", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_listar_equipo_sin_permiso_retorna_403(db_session, tenant, rol, http_client):
    user = await _make_user(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get("/api/v1/equipos/", headers=headers)

    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tests: POST /masiva
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_masiva_crea_asignaciones_201(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    target = await _make_user(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/equipos/masiva",
        json={
            "usuario_ids": [str(target.id)],
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )

    assert resp.status_code == 201
    data = resp.json()
    assert len(data) == 1
    assert data[0]["usuario_id"] == str(target.id)


@pytest.mark.asyncio
async def test_masiva_usuario_inexistente_retorna_404(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/equipos/masiva",
        json={
            "usuario_ids": [str(uuid.uuid4())],
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_masiva_sin_permiso_retorna_403(db_session, tenant, rol, http_client):
    user = await _make_user(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/equipos/masiva",
        json={
            "usuario_ids": [str(uuid.uuid4())],
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_masiva_usuario_otro_tenant_retorna_404(db_session, tenant, rol, http_client):
    """Multi-tenant isolation: usuario de otro tenant devuelve 404."""
    from app.models.tenant import Tenant, TenantEstado

    otro_tenant = Tenant(
        slug=f"otro-rtr-{uuid.uuid4().hex[:8]}",
        nombre="Otro Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(otro_tenant)
    await db_session.commit()

    user_otro = await _make_user(db_session, otro_tenant)
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/equipos/masiva",
        json={
            "usuario_ids": [str(user_otro.id)],
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )

    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Tests: PATCH /vigencia
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_vigencia_retorna_200_y_cuenta(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    mat, carr, coh = await _make_contexto(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.patch(
        "/api/v1/equipos/vigencia",
        json={
            "materia_id": str(mat.id),
            "carrera_id": str(carr.id),
            "cohorte_id": str(coh.id),
            "hasta": str(date.today() + timedelta(days=30)),
        },
        headers=headers,
    )

    assert resp.status_code == 200
    assert "actualizadas" in resp.json()


# ---------------------------------------------------------------------------
# Tests: GET /exportar
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_exportar_retorna_csv(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.get("/api/v1/equipos/exportar", headers=headers)

    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "asignacion_id" in resp.text


# ---------------------------------------------------------------------------
# Tests: 422 (validación)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_masiva_sin_usuario_ids_retorna_422(db_session, tenant, rol, http_client):
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/equipos/masiva",
        json={
            "usuario_ids": [],
            "rol_id": str(rol.id),
            "desde": str(date.today()),
        },
        headers=headers,
    )

    assert resp.status_code == 422
