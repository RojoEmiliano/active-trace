"""
tests/test_perfil.py — TDD tests para el módulo de perfil propio (C-20).

Strict TDD:
  Task 9.1 RED  — test_get_perfil_200_retorna_campos_del_usuario
  Task 9.2 GREEN — implementar GET /api/v1/perfil mínimo (ya implementado)
  Task 9.3 TRIANGULATE — test_patch_perfil_200_campos_editables
  Task 9.4 — test_patch_perfil_422_campo_cuil_rechazado
  Task 9.5 — test_get_perfil_401_sin_auth
  Task 9.6 REFACTOR — helpers extraídos en funciones de módulo
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# _drop_all_clean — patrón de limpieza de ENUM (igual que otros tests)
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
# Task 9.6 — Helpers extraídos (REFACTOR)
# ---------------------------------------------------------------------------

def _make_app(test_engine) -> FastAPI:
    from app.core.database import get_db
    from app.main import create_app

    application = create_app()

    async def override_db():
        factory = async_sessionmaker(
            bind=test_engine, class_=AsyncSession,
            expire_on_commit=False, autoflush=False, autocommit=False,
        )
        async with factory() as session:
            yield session

    application.dependency_overrides[get_db] = override_db
    return application


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token
    return create_access_token(str(user_id), str(tenant_id), roles=[])


async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"pf-{uuid.uuid4().hex[:8]}",
        nombre="Test Perfil Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
    return t


async def _make_usuario(session, tenant_id, nombre="Juan", apellidos="Perez"):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P@ss!"),
        tenant_id=tenant_id,
        nombre=nombre,
        apellidos=apellidos,
    )
    session.add(u)
    await session.commit()
    return u


# ---------------------------------------------------------------------------
# Task 9.1 RED → 9.2 GREEN — GET /api/v1/perfil retorna 200 con campos del usuario
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_perfil_200_retorna_campos_del_usuario(db_session, test_engine):
    """GET /api/v1/perfil retorna 200 con los campos del usuario autenticado."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id, nombre="Ana", apellidos="Lopez")

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/perfil",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["nombre"] == "Ana"
    assert data["apellidos"] == "Lopez"
    assert "id" in data
    assert "email" in data


# ---------------------------------------------------------------------------
# Task 9.3 TRIANGULATE — PATCH /api/v1/perfil actualiza campos editables
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_patch_perfil_200_campos_editables(db_session, test_engine):
    """PATCH /api/v1/perfil con campos editables → 200 con datos actualizados."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    payload = {
        "nombre": "Carlos",
        "apellidos": "Gomez",
        "banco": "Banco Nacion",
        "regional": "Buenos Aires",
        "facturador": True,
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            "/api/v1/perfil",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["nombre"] == "Carlos"
    assert data["apellidos"] == "Gomez"
    assert data["banco"] == "Banco Nacion"
    assert data["regional"] == "Buenos Aires"
    assert data["facturador"] is True


@pytest.mark.asyncio
async def test_patch_perfil_200_patch_parcial(db_session, test_engine):
    """PATCH /api/v1/perfil con un solo campo → actualiza solo ese campo."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id, nombre="Original", apellidos="Apellido")

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            "/api/v1/perfil",
            headers={"Authorization": f"Bearer {token}"},
            json={"nombre": "Modificado"},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["nombre"] == "Modificado"
    assert data["apellidos"] == "Apellido"  # no cambió


# ---------------------------------------------------------------------------
# Task 9.4 — PATCH /api/v1/perfil con campo `cuil` → 422 (extra='forbid')
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_patch_perfil_422_campo_cuil_rechazado(db_session, test_engine):
    """PATCH /api/v1/perfil con campo cuil en el body → 422 (extra='forbid')."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            "/api/v1/perfil",
            headers={"Authorization": f"Bearer {token}"},
            json={"cuil": "20-12345678-9"},
        )

    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_patch_perfil_422_campo_dni_rechazado(db_session, test_engine):
    """PATCH /api/v1/perfil con campo dni en el body → 422 (extra='forbid')."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            "/api/v1/perfil",
            headers={"Authorization": f"Bearer {token}"},
            json={"dni": "12345678"},
        )

    assert resp.status_code == 422, resp.text


# ---------------------------------------------------------------------------
# Task 9.5 — GET /api/v1/perfil sin auth → 401
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_perfil_401_sin_auth(test_engine):
    """GET /api/v1/perfil sin token → 401."""
    app = _make_app(test_engine)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/perfil")

    assert resp.status_code == 401, resp.text


@pytest.mark.asyncio
async def test_patch_perfil_401_sin_auth(test_engine):
    """PATCH /api/v1/perfil sin token → 401."""
    app = _make_app(test_engine)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch("/api/v1/perfil", json={"nombre": "Test"})

    assert resp.status_code == 401, resp.text
