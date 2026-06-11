"""
tests/test_factura_router.py — TDD E2E tests para el router de facturas (C-18).

Strict TDD:
  6.5 RED: test_crear_factura_usuario_facturante
      GREEN: implementar POST /api/v1/facturas
      TRIANGULATE: test_crear_factura_usuario_no_facturante_devuelve_403,
                   test_cambiar_estado_a_abonada
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


async def _drop_all_clean(conn) -> None:
    from app.core.database import Base
    import app.models  # noqa: F401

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
# Helpers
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
    t = Tenant(slug=f"fac-{uuid.uuid4().hex[:8]}", nombre="Factura Test", estado=TenantEstado.activo)
    session.add(t)
    await session.commit()
    return t


async def _make_usuario(session, tenant_id, facturador=False):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"fac-u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_id,
        facturador=facturador,
    )
    session.add(u)
    await session.commit()
    return u


async def _grant_permission(session, tenant_id, user_id, permission_name):
    from sqlalchemy import select
    from app.models.permiso import Permiso
    from app.repositories.rol_repo import RolRepository

    stmt = select(Permiso).where(Permiso.nombre == permission_name)
    result = await session.execute(stmt)
    permiso = result.scalar_one_or_none()
    if permiso is None:
        permiso = Permiso()
        permiso.nombre = permission_name
        session.add(permiso)
        await session.flush()

    repo = RolRepository(session, tenant_id)
    rol_name = f"ROL_{permission_name.replace(':', '_').upper()}_{uuid.uuid4().hex[:4]}"
    rol = await repo.create(rol_name)
    await session.flush()
    await repo.add_permiso(rol.id, permiso.id)
    await repo.asignar_rol(user_id, rol.id)
    await session.commit()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_factura_usuario_facturante(db_session, test_engine):
    """RED test: POST /api/v1/facturas con usuario facturador → 201."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    facturador = await _make_usuario(db_session, tenant.id, facturador=True)
    await _grant_permission(db_session, tenant.id, actor.id, "facturas:gestionar")

    app = _make_app(test_engine)
    token = _token(actor.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/facturas/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "usuario_id": str(facturador.id),
                "periodo": "2025-07",
                "detalle": "Honorarios julio 2025",
            },
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["estado"] == "pendiente"
    assert data["usuario_id"] == str(facturador.id)


@pytest.mark.asyncio
async def test_crear_factura_usuario_no_facturante_devuelve_403(db_session, test_engine):
    """TRIANGULATE: usuario.facturador=False → 403 Forbidden."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    no_facturador = await _make_usuario(db_session, tenant.id, facturador=False)
    await _grant_permission(db_session, tenant.id, actor.id, "facturas:gestionar")

    app = _make_app(test_engine)
    token = _token(actor.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/facturas/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "usuario_id": str(no_facturador.id),
                "periodo": "2025-07",
                "detalle": "Honorarios julio 2025",
            },
        )

    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_cambiar_estado_a_abonada(db_session, test_engine):
    """TRIANGULATE: PATCH /{id}/estado → estado=abonada."""
    from app.models.factura import Factura, FacturaEstado

    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    facturador = await _make_usuario(db_session, tenant.id, facturador=True)
    await _grant_permission(db_session, tenant.id, actor.id, "facturas:gestionar")

    factura = Factura(
        tenant_id=tenant.id,
        usuario_id=facturador.id,
        periodo="2025-07",
        detalle="Test",
        estado=FacturaEstado.pendiente,
    )
    db_session.add(factura)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(actor.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            f"/api/v1/facturas/{factura.id}/estado",
            headers={"Authorization": f"Bearer {token}"},
            json={"estado": "abonada"},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["estado"] == "abonada"
    assert data["abonada_at"] is not None
