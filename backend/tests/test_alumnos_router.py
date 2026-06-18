"""
tests/test_alumnos_router.py — E2E tests para GET /api/v1/alumnos/me/situacion.

Strict TDD: RED → GREEN → TRIANGULATE.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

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
async def http_client(test_engine, app):
    from app.core.database import get_db
    from sqlalchemy.ext.asyncio import async_sessionmaker

    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession,
        expire_on_commit=False, autoflush=False, autocommit=False,
    )

    async def override_get_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"al-{uuid.uuid4().hex[:8]}", nombre="Test Alumno", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_usuario(session, tenant_id, email: str | None = None):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = email or f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        tenant_id=tenant_id,
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
    )
    session.add(u)
    await session.flush()
    return u


def _auth_headers(user_id, tenant_id):
    from app.core.security import create_access_token
    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id,
        codigo=f"CAR-{uuid.uuid4().hex[:4].upper()}",
        nombre="Carrera Test",
        estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    c = Cohorte(
        tenant_id=tenant_id,
        carrera_id=carrera_id,
        nombre="2026-S1",
        anio=2026,
        vig_desde=date(2026, 3, 1),
        estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado, MateriaTipo
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"MAT-{uuid.uuid4().hex[:4].upper()}",
        nombre="Materia Test",
        tipo=MateriaTipo.troncal,
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_version_padron(session, tenant_id, materia_id, cohorte_id, cargado_por_id):
    from app.models.version_padron import VersionPadron
    vp = VersionPadron(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        cargado_por=cargado_por_id,
        cargado_at=datetime.now(timezone.utc),
        activa=True,
    )
    session.add(vp)
    await session.flush()
    return vp


async def _make_entrada_padron(session, tenant_id, version_id, email: str, usuario_id=None):
    from app.core.security import compute_email_lookup_hash
    from app.models.entrada_padron import EntradaPadron
    ep = EntradaPadron(
        tenant_id=tenant_id,
        version_id=version_id,
        usuario_id=usuario_id,
        nombre="Ana",
        apellidos="García",
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
    )
    session.add(ep)
    await session.flush()
    return ep


async def _make_rol_simple(session, tenant_id):
    from app.repositories.rol_repo import RolRepository
    repo = RolRepository(session, tenant_id)
    rol = await repo.create(f"ROL_{uuid.uuid4().hex[:6]}")
    await session.flush()
    return rol


async def _make_asignacion(session, tenant_id, usuario_id, rol_id, materia_id=None):
    from app.models.asignacion import Asignacion
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        desde=date.today(),
        materia_id=materia_id,
    )
    session.add(a)
    await session.flush()
    return a


async def _make_calificacion(session, tenant_id, entrada_padron_id, materia_id, asignacion_id, actividad: str, aprobado: bool):
    from app.models.calificacion import Calificacion, OrigenCalificacion
    cal = Calificacion(
        tenant_id=tenant_id,
        entrada_padron_id=entrada_padron_id,
        materia_id=materia_id,
        asignacion_id=asignacion_id,
        actividad=actividad,
        nota_numerica=80.0 if aprobado else 40.0,
        aprobado=aprobado,
        origen=OrigenCalificacion.importado,
        importado_at=datetime.now(timezone.utc),
    )
    session.add(cal)
    await session.flush()
    return cal


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_situacion_usuario_sin_padron(db_session, http_client):
    """Alumno autenticado sin entradas en el padrón → 200 con materias vacías."""
    tenant = await _make_tenant(db_session)
    alumno = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    resp = await http_client.get(
        "/api/v1/alumnos/me/situacion",
        headers=_auth_headers(alumno.id, tenant.id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["materias"] == []


@pytest.mark.asyncio
async def test_situacion_usuario_con_calificaciones(db_session, http_client):
    """Alumno en padrón con calificaciones → 200 con materias y calificaciones."""
    tenant = await _make_tenant(db_session)
    email = f"alumno-{uuid.uuid4().hex[:8]}@utn.edu"
    alumno = await _make_usuario(db_session, tenant.id, email=email)
    docente = await _make_usuario(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id, cohorte.id, docente.id)
    ep = await _make_entrada_padron(db_session, tenant.id, vp.id, email, usuario_id=alumno.id)
    rol = await _make_rol_simple(db_session, tenant.id)
    asig = await _make_asignacion(db_session, tenant.id, docente.id, rol.id, materia.id)
    await _make_calificacion(db_session, tenant.id, ep.id, materia.id, asig.id, "TP1", aprobado=True)
    await _make_calificacion(db_session, tenant.id, ep.id, materia.id, asig.id, "TP2", aprobado=False)
    await db_session.commit()

    resp = await http_client.get(
        "/api/v1/alumnos/me/situacion",
        headers=_auth_headers(alumno.id, tenant.id),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["materias"]) == 1
    m = data["materias"][0]
    assert m["materia_nombre"] == "Materia Test"
    assert len(m["calificaciones"]) == 2
    assert m["total"] == 2
    assert m["aprobadas"] == 1


@pytest.mark.asyncio
async def test_situacion_no_autenticado(http_client):
    """Sin token → 401."""
    resp = await http_client.get("/api/v1/alumnos/me/situacion")
    assert resp.status_code == 401
