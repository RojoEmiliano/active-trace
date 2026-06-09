"""
tests/test_comunicacion_router.py — Tests de integración para /api/v1/comunicaciones (C-12).

Strict TDD:
  Task 8.1 — _drop_all_clean para ENUM isolation
  Task 8.2 — preview requiere permiso comunicacion:enviar
  Task 8.3 — encolar retorna lote_id, mensajes quedan en Pendiente
  Task 8.4 — aprobar lote: 403 sin permiso, pasa a Enviando con permiso
  Task 8.5 — panel: filtro por estado, filtro por lote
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
# Task 8.1 — _drop_all_clean (ENUM isolation)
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
    t = Tenant(slug=f"cr-{uuid.uuid4().hex[:8]}", nombre="Test CR", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Programacion II",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id, codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    c = Cohorte(
        tenant_id=tenant_id, carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_loader_user(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"loader-{uuid.uuid4().hex[:6]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def _make_version_padron(session, tenant_id, materia_id):
    from datetime import datetime, UTC
    from app.models.version_padron import VersionPadron
    carrera = await _make_carrera(session, tenant_id)
    cohorte = await _make_cohorte(session, tenant_id, carrera.id)
    loader = await _make_loader_user(session, tenant_id)
    vp = VersionPadron(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte.id,
        cargado_por=loader.id,
        cargado_at=datetime.now(UTC),
        activa=True,
    )
    session.add(vp)
    await session.flush()
    return vp


async def _make_entrada(session, tenant_id, version_id, nombre="Test", apellidos="User", comision="A"):
    from app.core.security import compute_email_lookup_hash
    from app.models.entrada_padron import EntradaPadron
    email = f"alu-{uuid.uuid4().hex[:8]}@test.com"
    e = EntradaPadron(
        tenant_id=tenant_id,
        version_id=version_id,
        nombre=nombre,
        apellidos=apellidos,
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        comision=comision,
    )
    session.add(e)
    await session.flush()
    return e


async def _make_user_con_permiso(session, tenant_obj, permiso_nombre):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"perm-{uuid.uuid4().hex[:8]}@t.com"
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

    p = await perm_repo.get_by_nombre(permiso_nombre)
    if p is None:
        p = Permiso(nombre=permiso_nombre)
        session.add(p)
        await session.flush()

    await rol_repo.add_permiso(r.id, p.id)
    await rol_repo.asignar_rol(u.id, r.id)
    await session.commit()
    return u


async def _make_user_sin_permiso(session, tenant_obj):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"noperm-{uuid.uuid4().hex[:8]}@t.com"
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
# Task 8.2 — preview requiere permiso comunicacion:enviar
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_preview_403_sin_permiso(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    user = await _make_user_sin_permiso(db_session, tenant)

    resp = await http_client.post(
        "/api/v1/comunicaciones/preview",
        json={
            "plantilla": {"asunto": "Hola", "cuerpo": "Texto {{nombre_alumno}}"},
            "alumno_ids": [str(uuid.uuid4())],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_preview_200_con_permiso(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    entrada = await _make_entrada(db_session, tenant.id, vp.id, nombre="Maria", apellidos="R")
    user = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")

    resp = await http_client.post(
        "/api/v1/comunicaciones/preview",
        json={
            "plantilla": {"asunto": "Hola {{nombre_alumno}}", "cuerpo": "Texto {{materia}}"},
            "alumno_ids": [str(entrada.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert "Maria R" in data["items"][0]["asunto_renderizado"]


# ---------------------------------------------------------------------------
# Task 8.3 — encolar retorna lote_id, mensajes quedan en Pendiente
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_encolar_retorna_lote_id(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="A", apellidos="B")
    user = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")

    resp = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "Recordatorio", "cuerpo": "Hola {{nombre_alumno}}"},
            "alumno_ids": [str(e1.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "lote_id" in data
    uuid.UUID(data["lote_id"])  # validates it's a valid UUID


@pytest.mark.asyncio
async def test_encolar_pendiente_sin_aprobar(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="C", apellidos="D")
    e2 = await _make_entrada(db_session, tenant.id, vp.id, nombre="E", apellidos="F")
    user = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")

    resp = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "Atraso", "cuerpo": "Hola {{nombre_alumno}} de {{materia}}"},
            "alumno_ids": [str(e1.id), str(e2.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 200
    lote_id = uuid.UUID(resp.json()["lote_id"])

    # Consultar panel: todos deben estar en Pendiente
    panel_resp = await http_client.get(
        f"/api/v1/comunicaciones/?lote_id={lote_id}",
        headers=_headers(user.id, tenant.id),
    )
    assert panel_resp.status_code == 200
    items = panel_resp.json()
    assert len(items) == 2
    assert all(i["estado"] == "Pendiente" for i in items)


# ---------------------------------------------------------------------------
# Task 8.4 — aprobar lote: 403 sin permiso, pasa a Enviando con permiso
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_aprobar_lote_403_sin_permiso(db_session, http_client):
    tenant = await _make_tenant(db_session)
    user_sin_perm = await _make_user_sin_permiso(db_session, tenant)

    resp = await http_client.put(
        f"/api/v1/comunicaciones/lotes/{uuid.uuid4()}/aprobar",
        json={"accion": "aprobar"},
        headers=_headers(user_sin_perm.id, tenant.id),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_aprobar_lote_pasa_a_enviando(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="G", apellidos="H")

    user_enviar = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")
    user_aprobar = await _make_user_con_permiso(db_session, tenant, "comunicacion:aprobar")

    # Encolar
    enqueue_resp = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "X", "cuerpo": "Y {{nombre_alumno}}"},
            "alumno_ids": [str(e1.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user_enviar.id, tenant.id),
    )
    assert enqueue_resp.status_code == 200
    lote_id = enqueue_resp.json()["lote_id"]

    # Aprobar
    aprobar_resp = await http_client.put(
        f"/api/v1/comunicaciones/lotes/{lote_id}/aprobar",
        json={"accion": "aprobar"},
        headers=_headers(user_aprobar.id, tenant.id),
    )
    assert aprobar_resp.status_code == 200
    assert aprobar_resp.json()["afectados"] == 1

    # Verificar estado
    panel_resp = await http_client.get(
        f"/api/v1/comunicaciones/?lote_id={lote_id}",
        headers=_headers(user_enviar.id, tenant.id),
    )
    items = panel_resp.json()
    assert all(i["estado"] == "Enviando" for i in items)


# ---------------------------------------------------------------------------
# Task 8.5 — panel: filtro por estado, filtro por lote
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_panel_filtro_por_estado(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="I", apellidos="J")
    user = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")

    # Encolar — estado Pendiente
    enqueue_resp = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "Z", "cuerpo": "W {{nombre_alumno}}"},
            "alumno_ids": [str(e1.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    assert enqueue_resp.status_code == 200

    # Filtro por estado=Pendiente → debe aparecer
    resp_pend = await http_client.get(
        "/api/v1/comunicaciones/?estado=Pendiente",
        headers=_headers(user.id, tenant.id),
    )
    assert resp_pend.status_code == 200
    items_pend = resp_pend.json()
    assert len(items_pend) >= 1
    assert all(i["estado"] == "Pendiente" for i in items_pend)

    # Filtro por estado=Enviando → no debe aparecer
    resp_env = await http_client.get(
        "/api/v1/comunicaciones/?estado=Enviando",
        headers=_headers(user.id, tenant.id),
    )
    assert resp_env.status_code == 200
    assert len(resp_env.json()) == 0


@pytest.mark.asyncio
async def test_panel_filtro_por_lote(db_session, http_client):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="K", apellidos="L")
    e2 = await _make_entrada(db_session, tenant.id, vp.id, nombre="M", apellidos="N")
    user = await _make_user_con_permiso(db_session, tenant, "comunicacion:enviar")

    # Lote 1: 1 mensaje
    resp1 = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "L1", "cuerpo": "{{nombre_alumno}}"},
            "alumno_ids": [str(e1.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    lote1 = resp1.json()["lote_id"]

    # Lote 2: 1 mensaje
    resp2 = await http_client.post(
        "/api/v1/comunicaciones/",
        json={
            "plantilla": {"asunto": "L2", "cuerpo": "{{nombre_alumno}}"},
            "alumno_ids": [str(e2.id)],
            "materia_id": str(materia.id),
        },
        headers=_headers(user.id, tenant.id),
    )
    lote2 = resp2.json()["lote_id"]

    # Filtrar por lote1 → solo 1 mensaje
    resp_l1 = await http_client.get(
        f"/api/v1/comunicaciones/?lote_id={lote1}",
        headers=_headers(user.id, tenant.id),
    )
    items = resp_l1.json()
    assert len(items) == 1
    assert items[0]["lote_id"] == lote1
