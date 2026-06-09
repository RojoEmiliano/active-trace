"""
tests/guardias/test_router.py — Tests de integración para /api/v1/guardias (C-13).

Strict TDD:
  Task 9.2:
  - POST guardia por TUTOR → 201
  - POST guardia por PROFESOR sin guardias:registrar → 403
  - GET guardias TUTOR ve solo las propias
  - GET guardias COORDINADOR ve todo el tenant
  - GET guardias/export → CSV descargable
  - GET guardias/export por TUTOR → 403
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, UTC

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
    t = Tenant(slug=f"gr-{uuid.uuid4().hex[:8]}", nombre="Test GR", estado=TenantEstado.activo)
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


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Programacion",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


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
    await session.flush()
    # asignar_rol ya crea un Asignacion internamente — devolver ese mismo
    # para que el test use el mismo ID que usará el router
    from app.repositories.asignacion_repo import AsignacionRepository
    asig_repo = AsignacionRepository(session, tenant_obj.id)
    asignaciones = await asig_repo.list_vigentes(usuario_id=u.id)
    a = asignaciones[0]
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
# Task 9.2 — POST guardia por TUTOR → 201
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_guardia_tutor_retorna_201(db_session, http_client):
    """RED → GREEN — POST /api/v1/guardias/ por TUTOR → 201."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    tutor, asignacion = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")

    resp = await http_client.post(
        "/api/v1/guardias/",
        json={
            "materia_id": str(materia.id),
            "fecha_hora": "2026-04-10T14:00:00Z",
            "duracion_minutos": 60,
        },
        headers=_headers(tutor.id, tenant.id),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["asignacion_id"] == str(asignacion.id)
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_post_guardia_con_notas(db_session, http_client):
    """Triangulación — POST guardia con notas opcionales."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    tutor, _ = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")

    resp = await http_client.post(
        "/api/v1/guardias/",
        json={
            "materia_id": str(materia.id),
            "fecha_hora": "2026-04-10T14:00:00Z",
            "duracion_minutos": 90,
            "notas": "Atendí dudas de álgebra",
        },
        headers=_headers(tutor.id, tenant.id),
    )
    assert resp.status_code == 201
    assert resp.json()["notas"] == "Atendí dudas de álgebra"


# ---------------------------------------------------------------------------
# Task 9.2 — POST guardia sin guardias:registrar → 403
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_guardia_sin_permiso_retorna_403(db_session, http_client):
    """RED → GREEN — usuario sin guardias:registrar → 403."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    user = await _make_user_sin_permiso(db_session, tenant)

    resp = await http_client.post(
        "/api/v1/guardias/",
        json={
            "materia_id": str(materia.id),
            "fecha_hora": "2026-04-10T14:00:00Z",
            "duracion_minutos": 60,
        },
        headers=_headers(user.id, tenant.id),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Task 9.2 — GET guardias TUTOR ve solo las propias
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_guardias_tutor_ve_solo_propias(db_session, http_client):
    """RED → GREEN — TUTOR con guardias:registrar ve solo sus propias guardias."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    tutor1, asig1 = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")
    tutor2, asig2 = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")

    # Tutor1 registra guardia
    await http_client.post(
        "/api/v1/guardias/",
        json={"materia_id": str(materia.id), "fecha_hora": "2026-04-10T14:00:00Z", "duracion_minutos": 60},
        headers=_headers(tutor1.id, tenant.id),
    )
    # Tutor2 registra guardia
    await http_client.post(
        "/api/v1/guardias/",
        json={"materia_id": str(materia.id), "fecha_hora": "2026-04-11T14:00:00Z", "duracion_minutos": 60},
        headers=_headers(tutor2.id, tenant.id),
    )

    # Tutor1 lista guardias — solo ve la suya
    resp = await http_client.get(
        "/api/v1/guardias/",
        headers=_headers(tutor1.id, tenant.id),
    )
    assert resp.status_code == 200
    guardias = resp.json()
    assert len(guardias) == 1
    assert guardias[0]["asignacion_id"] == str(asig1.id)


# ---------------------------------------------------------------------------
# Task 9.2 — GET guardias COORDINADOR ve todo el tenant
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_guardias_coordinador_ve_todo_tenant(db_session, http_client):
    """Triangulación — COORDINADOR con guardias:ver ve todas."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    tutor1, _ = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")
    tutor2, _ = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")
    coord, _ = await _make_user_con_permiso(db_session, tenant, "guardias:ver")

    await http_client.post(
        "/api/v1/guardias/",
        json={"materia_id": str(materia.id), "fecha_hora": "2026-04-10T14:00:00Z", "duracion_minutos": 60},
        headers=_headers(tutor1.id, tenant.id),
    )
    await http_client.post(
        "/api/v1/guardias/",
        json={"materia_id": str(materia.id), "fecha_hora": "2026-04-11T14:00:00Z", "duracion_minutos": 60},
        headers=_headers(tutor2.id, tenant.id),
    )

    resp = await http_client.get(
        "/api/v1/guardias/",
        headers=_headers(coord.id, tenant.id),
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# ---------------------------------------------------------------------------
# Task 9.2 — GET guardias/export → CSV descargable
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_guardias_export_retorna_csv(db_session, http_client):
    """RED → GREEN — GET /api/v1/guardias/export retorna CSV."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    tutor, _ = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")
    coord, _ = await _make_user_con_permiso(db_session, tenant, "guardias:ver")

    # Registrar una guardia
    await http_client.post(
        "/api/v1/guardias/",
        json={"materia_id": str(materia.id), "fecha_hora": "2026-04-10T14:00:00Z", "duracion_minutos": 60},
        headers=_headers(tutor.id, tenant.id),
    )

    resp = await http_client.get(
        "/api/v1/guardias/export",
        headers=_headers(coord.id, tenant.id),
    )
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "attachment" in resp.headers["content-disposition"]
    assert "guardias.csv" in resp.headers["content-disposition"]
    # CSV tiene encabezados y datos
    lines = resp.text.strip().split("\n")
    assert len(lines) == 2  # encabezados + 1 guardia


@pytest.mark.asyncio
async def test_get_guardias_export_sin_guardias_solo_encabezados(db_session, http_client):
    """Triangulación — sin guardias export retorna solo encabezados."""
    tenant = await _make_tenant(db_session)
    coord, _ = await _make_user_con_permiso(db_session, tenant, "guardias:ver")

    resp = await http_client.get(
        "/api/v1/guardias/export",
        headers=_headers(coord.id, tenant.id),
    )
    assert resp.status_code == 200
    lines = [l for l in resp.text.strip().split("\n") if l]
    assert len(lines) == 1


# ---------------------------------------------------------------------------
# Task 9.2 — GET guardias/export por TUTOR → 403
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_guardias_export_tutor_retorna_403(db_session, http_client):
    """RED → GREEN — TUTOR sin guardias:ver → 403 en /export."""
    tenant = await _make_tenant(db_session)
    tutor, _ = await _make_user_con_permiso(db_session, tenant, "guardias:registrar")

    resp = await http_client.get(
        "/api/v1/guardias/export",
        headers=_headers(tutor.id, tenant.id),
    )
    assert resp.status_code == 403
