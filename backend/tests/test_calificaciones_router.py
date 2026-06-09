"""
tests/test_calificaciones_router.py — E2E tests para /api/v1/calificaciones (C-10, Task 9.4).

Valida:
  - POST /importar?confirmar=false         → 200 CalificacionPreview
  - POST /importar?confirmar=true          → 201 CalificacionCargarResponse
  - GET /                                  → 200 list[CalificacionRead]
  - sin permiso                            → 403
  - aislamiento multi-tenant
"""
import csv
import io
import uuid
from datetime import date

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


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
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"rcal-{uuid.uuid4().hex[:8]}", nombre="Cal Tenant", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"rcalb-{uuid.uuid4().hex[:8]}", nombre="Cal Tenant B", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def ctx(db_session, tenant):
    from app.models.asignacion import Asignacion
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.rol import Rol

    mat = Materia(tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(tenant_id=tenant.id, carrera_id=carr.id, nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025, vig_desde=date.today(), estado=CohorteEstado.activa)
    db_session.add(coh)
    await db_session.flush()

    rol = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(rol)
    await db_session.flush()

    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"actor-{uuid.uuid4().hex[:8]}@t.com"
    actor = Usuario(email=email, email_lookup_hash=compute_email_lookup_hash(email), password_hash=hash_password("P!"), tenant_id=tenant.id)
    db_session.add(actor)
    await db_session.flush()

    asig = Asignacion(tenant_id=tenant.id, usuario_id=actor.id, rol_id=rol.id, desde=date.today())
    db_session.add(asig)
    await db_session.commit()

    return {"mat": mat, "asig": asig, "actor": actor, "rol": rol}


async def _make_admin(db_session, tenant_obj, rol_obj):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-cal-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"), tenant_id=tenant_obj.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    rol_repo = RolRepository(db_session, tenant_obj.id)
    r = await rol_repo.create(f"ADMIN_CAL_{uuid.uuid4().hex[:6]}")
    await db_session.flush()

    for nombre_permiso in ["calificaciones:importar", "calificaciones:ver"]:
        p = await perm_repo.get_by_nombre(nombre_permiso)
        if p is None:
            p = Permiso(nombre=nombre_permiso)
            db_session.add(p)
            await db_session.flush()
        await rol_repo.add_permiso(r.id, p.id)

    await rol_repo.asignar_rol(u.id, r.id)
    await db_session.commit()
    return u


async def _make_user(db_session, tenant_obj):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"user-cal-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(email=email, email_lookup_hash=compute_email_lookup_hash(email), password_hash=hash_password("Pass!"), tenant_id=tenant_obj.id)
    db_session.add(u)
    await db_session.commit()
    return u


def _headers(user_id, tenant_id):
    from app.core.security import create_access_token
    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


def _csv_file(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


SAMPLE_ROWS = [
    {"nombre": "Ana", "email": "ana@x.com", "TP1": "80", "TP2": "55"},
    {"nombre": "Luis", "email": "luis@x.com", "TP1": "70", "TP2": "90"},
]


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
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_preview_retorna_200(db_session, tenant, ctx, http_client):
    """RED → GREEN: POST /importar?confirmar=false → 200 con actividades."""
    admin = await _make_admin(db_session, tenant, ctx["rol"])
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/calificaciones/importar",
        params={"materia_id": str(ctx["mat"].id), "asignacion_id": str(ctx["asig"].id), "confirmar": "false"},
        files={"file": ("notas.csv", _csv_file(SAMPLE_ROWS), "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert "actividades" in body
    assert len(body["actividades"]) >= 1


@pytest.mark.asyncio
async def test_cargar_retorna_201(db_session, tenant, ctx, http_client):
    """TRIANGULATE: POST /importar?confirmar=true → 201 con importadas."""
    admin = await _make_admin(db_session, tenant, ctx["rol"])
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/calificaciones/importar",
        params={
            "materia_id": str(ctx["mat"].id),
            "asignacion_id": str(ctx["asig"].id),
            "confirmar": "true",
            "actividades": ["TP1", "TP2"],
        },
        files={"file": ("notas.csv", _csv_file(SAMPLE_ROWS), "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 201
    assert resp.json()["importadas"] == 4


@pytest.mark.asyncio
async def test_listar_retorna_200(db_session, tenant, ctx, http_client):
    """TRIANGULATE: GET / → 200 lista."""
    admin = await _make_admin(db_session, tenant, ctx["rol"])
    headers = _headers(admin.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/calificaciones/",
        params={"materia_id": str(ctx["mat"].id), "asignacion_id": str(ctx["asig"].id)},
        headers=headers,
    )

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_sin_permiso_retorna_403(db_session, tenant, ctx, http_client):
    """TRIANGULATE: usuario sin permiso → 403."""
    user = await _make_user(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.post(
        "/api/v1/calificaciones/importar",
        params={"materia_id": str(ctx["mat"].id), "asignacion_id": str(ctx["asig"].id), "confirmar": "false"},
        files={"file": ("notas.csv", _csv_file(SAMPLE_ROWS), "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_aislamiento_tenant(db_session, tenant, tenant_b, ctx, http_client):
    """TRIANGULATE: tenant_b no ve calificaciones de tenant_a."""
    admin_b = await _make_admin(db_session, tenant_b, ctx["rol"])
    headers_b = _headers(admin_b.id, tenant_b.id)

    resp = await http_client.get(
        "/api/v1/calificaciones/",
        params={"materia_id": str(ctx["mat"].id), "asignacion_id": str(ctx["asig"].id)},
        headers=headers_b,
    )

    assert resp.status_code == 200
    assert resp.json() == []
