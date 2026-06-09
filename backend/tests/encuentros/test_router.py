"""
tests/encuentros/test_router.py — Tests de integración para /api/v1/encuentros (C-13).

Strict TDD:
  Task 8.2:
  - POST slot recurrente → crea slot + instancias correctas
  - POST slot con cant_semanas=0 sin fecha_unica → 422
  - PUT instancia → actualiza campos
  - PUT instancia de otro tenant → 404
  - GET html devuelve content-type text/html
  - GET admin con COORDINADOR → 200
  - GET admin con PROFESOR sin encuentros:ver → 403
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# ENUM isolation helpers
# ---------------------------------------------------------------------------

async def _drop_all_clean(conn) -> None:
    from app.core.database import Base
    import app.models  # noqa: F401
    from sqlalchemy import text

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


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Helpers de datos
# ---------------------------------------------------------------------------

async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"er-{uuid.uuid4().hex[:8]}", nombre="Test ER", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_usuario(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def _make_asignacion(session, tenant_id, usuario_id, rol_id):
    from app.models.asignacion import Asignacion
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        desde=date.today(),
    )
    session.add(a)
    await session.flush()
    return a


async def _make_user_con_permiso(session, tenant_obj, *permisos):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"p-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_obj.id,
    )
    session.add(u)
    await session.flush()

    perm_repo = PermisoRepository(session)
    rol_repo = RolRepository(session, tenant_obj.id)
    r = await rol_repo.create(f"R_{uuid.uuid4().hex[:6]}")
    await session.flush()

    for perm_nombre in permisos:
        p = await perm_repo.get_by_nombre(perm_nombre)
        if p is None:
            p = Permiso(nombre=perm_nombre)
            session.add(p)
            await session.flush()
        await rol_repo.add_permiso(r.id, p.id)

    await rol_repo.asignar_rol(u.id, r.id)

    # También crear asignación para este usuario
    a = await _make_asignacion(session, tenant_obj.id, u.id, r.id)

    await session.commit()
    return u, a


async def _make_user_sin_permiso(session, tenant_obj):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"np-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_obj.id,
    )
    session.add(u)
    await session.commit()
    return u


def _headers(user_id, tenant_id):
    from app.core.security import create_access_token
    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def http_client(test_engine, app):
    from app.core.database import get_db

    async def override_get_db():
        factory = async_sessionmaker(
            bind=test_engine, class_=AsyncSession, expire_on_commit=False,
            autoflush=False, autocommit=False,
        )
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Task 8.2 — POST slot recurrente crea slot + instancias
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_slot_recurrente_crea_instancias(db_session, http_client):
    """RED → GREEN — POST /api/v1/encuentros/slots recurrente."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 4,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Test Recurrente",
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "slot" in data
    assert "instancias" in data
    assert len(data["instancias"]) == 4


@pytest.mark.asyncio
async def test_post_slot_recurrente_fechas_correctas(db_session, http_client):
    """Triangulación — las fechas de las instancias son semanales."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 2,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Test Fechas",
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 201
    instancias = resp.json()["instancias"]
    fechas = [i["fecha_hora"][:10] for i in instancias]
    assert "2026-03-02" in fechas
    assert "2026-03-09" in fechas


# ---------------------------------------------------------------------------
# Task 8.2 — POST slot con cant_semanas=0 sin fecha_unica → 422
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_slot_cant_semanas_0_sin_fecha_unica_retorna_422(db_session, http_client):
    """RED → GREEN — cant_semanas=0 sin fecha_unica → 422."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 0,
            "duracion_minutos": 60,
            "titulo": "Único sin fecha",
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_post_slot_cant_semanas_53_retorna_422(db_session, http_client):
    """Triangulación — cant_semanas=53 → 422."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 53,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Test",
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Task 8.2 — PUT instancia → actualiza campos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_put_instancia_actualiza_estado(db_session, http_client):
    """RED → GREEN — PUT /api/v1/encuentros/instancias/{id} actualiza estado."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    # Crear slot primero
    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 1,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Test PUT",
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 201
    instancia_id = resp.json()["instancias"][0]["id"]

    # Actualizar instancia
    put_resp = await http_client.put(
        f"/api/v1/encuentros/instancias/{instancia_id}",
        json={"estado": "Cancelado"},
        headers=_headers(user.id, tenant.id),
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["estado"] == "Cancelado"


@pytest.mark.asyncio
async def test_put_instancia_video_url_con_realizado(db_session, http_client):
    """Triangulación — PUT con estado=Realizado + video_url es válido."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 1,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Test Video",
        },
        headers=_headers(user.id, tenant.id),
    )
    instancia_id = resp.json()["instancias"][0]["id"]

    put_resp = await http_client.put(
        f"/api/v1/encuentros/instancias/{instancia_id}",
        json={"estado": "Realizado", "video_url": "https://ejemplo.com/video"},
        headers=_headers(user.id, tenant.id),
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["video_url"] == "https://ejemplo.com/video"


# ---------------------------------------------------------------------------
# Task 8.2 — PUT instancia de otro tenant → 404
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_put_instancia_otro_tenant_retorna_404(db_session, http_client):
    """RED → GREEN — instancia de otro tenant → 404."""
    # Tenant 1 crea la instancia
    tenant1 = await _make_tenant(db_session)
    user1, asignacion1 = await _make_user_con_permiso(db_session, tenant1, "encuentros:gestionar")

    resp = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion1.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 1,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "T1",
        },
        headers=_headers(user1.id, tenant1.id),
    )
    instancia_id = resp.json()["instancias"][0]["id"]

    # Tenant 2 intenta editar → 404
    from app.models.tenant import Tenant, TenantEstado
    t2 = Tenant(slug=f"t2r-{uuid.uuid4().hex[:8]}", nombre="T2", estado=TenantEstado.activo)
    db_session.add(t2)
    await db_session.flush()
    user2, _ = await _make_user_con_permiso(db_session, t2, "encuentros:gestionar")

    put_resp = await http_client.put(
        f"/api/v1/encuentros/instancias/{instancia_id}",
        json={"estado": "Cancelado"},
        headers=_headers(user2.id, t2.id),
    )
    assert put_resp.status_code == 404


# ---------------------------------------------------------------------------
# Task 8.2 — GET html devuelve content-type text/html
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_html_devuelve_text_html(db_session, http_client):
    """RED → GREEN — GET /html retorna content-type text/html."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    # Crear algunas instancias primero
    await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(asignacion.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 2,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "HTML Test",
        },
        headers=_headers(user.id, tenant.id),
    )

    resp = await http_client.get(
        f"/api/v1/encuentros/html?asignacion_id={asignacion.id}",
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "<" in resp.text  # tiene etiquetas HTML


@pytest.mark.asyncio
async def test_get_html_sin_encuentros_retorna_fragmento_vacio(db_session, http_client):
    """Triangulación — sin instancias retorna fragmento HTML vacío."""
    tenant = await _make_tenant(db_session)
    user, asignacion = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.get(
        f"/api/v1/encuentros/html?asignacion_id={asignacion.id}",
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 200
    assert "No hay encuentros" in resp.text


# ---------------------------------------------------------------------------
# Task 8.2 — GET admin con COORDINADOR → 200
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_admin_con_permiso_encuentros_ver(db_session, http_client):
    """RED → GREEN — GET /admin con encuentros:ver → 200."""
    tenant = await _make_tenant(db_session)
    coord, coord_asig = await _make_user_con_permiso(db_session, tenant, "encuentros:ver")

    resp = await http_client.get(
        "/api/v1/encuentros/admin",
        headers=_headers(coord.id, tenant.id),
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_admin_filtro_por_estado(db_session, http_client):
    """Triangulación — filtro por estado en GET /admin."""
    tenant = await _make_tenant(db_session)
    coord, coord_asig = await _make_user_con_permiso(db_session, tenant, "encuentros:ver", "encuentros:gestionar")

    # Crear instancia y cambiarla a Realizado
    resp_slot = await http_client.post(
        "/api/v1/encuentros/slots",
        json={
            "asignacion_id": str(coord_asig.id),
            "tipo": "Sincrónico",
            "modalidad": "Virtual",
            "cant_semanas": 1,
            "fecha_inicio": "2026-03-02",
            "duracion_minutos": 60,
            "titulo": "Admin Filtro",
        },
        headers=_headers(coord.id, tenant.id),
    )
    instancia_id = resp_slot.json()["instancias"][0]["id"]
    await http_client.put(
        f"/api/v1/encuentros/instancias/{instancia_id}",
        json={"estado": "Realizado"},
        headers=_headers(coord.id, tenant.id),
    )

    # Filtrar por Realizado
    resp = await http_client.get(
        "/api/v1/encuentros/admin?estado=Realizado",
        headers=_headers(coord.id, tenant.id),
    )
    assert resp.status_code == 200
    for inst in resp.json():
        assert inst["estado"] == "Realizado"


# ---------------------------------------------------------------------------
# Task 8.2 — GET admin con PROFESOR sin permiso → 403
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_admin_sin_permiso_retorna_403(db_session, http_client):
    """RED → GREEN — GET /admin sin encuentros:ver → 403."""
    tenant = await _make_tenant(db_session)
    user, _ = await _make_user_con_permiso(db_session, tenant, "encuentros:gestionar")

    resp = await http_client.get(
        "/api/v1/encuentros/admin",
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 403
