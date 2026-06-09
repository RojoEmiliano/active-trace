"""
tests/test_padron_router.py — E2E tests para /api/v1/padron (C-09, Task 10.5).

Valida:
  - POST /cargar?confirmar=false         → 200 PadronCargaPreview
  - POST /cargar?confirmar=true          → 201 VersionPadronRead
  - POST /vaciar                         → 200 PadronVaciarResponse
  - sin permiso                          → 403
  - aislamiento multi-tenant             → tenant_b no puede ver versiones de tenant_a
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
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"rtr-pd-{uuid.uuid4().hex[:8]}", nombre="Padron Router Tenant", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"rtr-pb-{uuid.uuid4().hex[:8]}", nombre="Padron Tenant B", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def ctx(db_session, tenant):
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado

    mat = Materia(tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=tenant.id, carrera_id=carr.id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.commit()
    return {"mat": mat, "coh": coh}


async def _make_admin(db_session, tenant_obj):
    """Crea usuario con permiso padron:cargar y padron:ver."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"admin-pd-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"), tenant_id=tenant_obj.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    rol_repo = RolRepository(db_session, tenant_obj.id)
    r = await rol_repo.create(f"ADMIN_PD_{uuid.uuid4().hex[:6]}")
    await db_session.flush()

    for nombre_permiso in ["padron:cargar", "padron:ver"]:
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

    email = f"user-pd-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"), tenant_id=tenant_obj.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


def _headers(user_id, tenant_id):
    from app.core.security import create_access_token
    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


def _csv_file(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue().encode("utf-8")


SAMPLE_ROWS = [
    {"nombre": "Ana", "apellidos": "García", "email": "ana@example.com"},
    {"nombre": "Luis", "apellidos": "Pérez", "email": "luis@example.com"},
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


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cargar_preview_retorna_200(db_session, tenant, ctx, http_client):
    """RED → GREEN: POST /cargar?confirmar=false → 200 con preview."""
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)
    file_bytes = _csv_file(SAMPLE_ROWS)

    resp = await http_client.post(
        "/api/v1/padron/cargar",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id), "confirmar": "false"},
        files={"file": ("padron.csv", file_bytes, "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["filas"] == 2
    assert "preview" in body


@pytest.mark.asyncio
async def test_cargar_confirmar_retorna_201(db_session, tenant, ctx, http_client):
    """TRIANGULATE: POST /cargar?confirmar=true → 201 con VersionPadronRead."""
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)
    file_bytes = _csv_file(SAMPLE_ROWS)

    resp = await http_client.post(
        "/api/v1/padron/cargar",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id), "confirmar": "true"},
        files={"file": ("padron.csv", file_bytes, "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 201
    body = resp.json()
    assert "id" in body
    assert body["activa"] is True


@pytest.mark.asyncio
async def test_vaciar_retorna_200(db_session, tenant, ctx, http_client):
    """TRIANGULATE: POST /vaciar → 200 con vaciadas."""
    admin = await _make_admin(db_session, tenant)
    headers = _headers(admin.id, tenant.id)
    file_bytes = _csv_file(SAMPLE_ROWS)

    # Cargar primero
    await http_client.post(
        "/api/v1/padron/cargar",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id), "confirmar": "true"},
        files={"file": ("padron.csv", file_bytes, "text/csv")},
        headers=headers,
    )

    resp = await http_client.post(
        "/api/v1/padron/vaciar",
        json={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 200
    assert resp.json()["vaciadas"] == 2


@pytest.mark.asyncio
async def test_cargar_sin_permiso_retorna_403(db_session, tenant, ctx, http_client):
    """TRIANGULATE: sin permiso padron:cargar → 403."""
    user = await _make_user(db_session, tenant)
    headers = _headers(user.id, tenant.id)
    file_bytes = _csv_file(SAMPLE_ROWS)

    resp = await http_client.post(
        "/api/v1/padron/cargar",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id), "confirmar": "false"},
        files={"file": ("padron.csv", file_bytes, "text/csv")},
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_aislamiento_tenant(db_session, tenant, tenant_b, ctx, http_client):
    """TRIANGULATE: tenant_b no ve versiones de tenant_a."""
    admin_a = await _make_admin(db_session, tenant)
    admin_b = await _make_admin(db_session, tenant_b)

    file_bytes = _csv_file(SAMPLE_ROWS)

    # tenant_a carga padrón
    await http_client.post(
        "/api/v1/padron/cargar",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id), "confirmar": "true"},
        files={"file": ("padron.csv", file_bytes, "text/csv")},
        headers=_headers(admin_a.id, tenant.id),
    )

    # tenant_b consulta versiones con la misma materia/cohorte — no debe ver nada de tenant_a
    resp = await http_client.get(
        "/api/v1/padron/versiones",
        params={"materia_id": str(ctx["mat"].id), "cohorte_id": str(ctx["coh"].id)},
        headers=_headers(admin_b.id, tenant_b.id),
    )

    assert resp.status_code == 200
    assert resp.json() == []
