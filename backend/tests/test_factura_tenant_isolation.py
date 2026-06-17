"""
tests/test_factura_tenant_isolation.py — TDD tests for Fix 1: factura_service tenant isolation (fix-tenant-isolation-gaps).

RED → GREEN → TRIANGULATE cycle verifying that crear() uses UsuarioRepository
with tenant scope instead of session.get() which bypasses tenant isolation.

Scenarios:
  1.2 RED: usuario_id from another tenant → HTTP 422
  1.4 TRIANGULATE: usuario_id from the active tenant (facturador=True) → success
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
    t = Tenant(
        slug=f"tenant-{uuid.uuid4().hex[:8]}",
        nombre="Test Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
    return t


async def _make_usuario(session, tenant_id, *, facturador: bool = False):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"user-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P@ssw0rd!"),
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
    rol_name = f"ROL_{uuid.uuid4().hex[:8]}"
    rol = await repo.create(rol_name)
    await session.flush()
    await repo.add_permiso(rol.id, permiso.id)
    await repo.asignar_rol(user_id, rol.id)
    await session.commit()


# ---------------------------------------------------------------------------
# Tests — Fix 1: Tenant isolation in factura_service.crear()
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crear_factura_con_usuario_de_otro_tenant_retorna_422(db_session, test_engine):
    """
    1.2 RED: crear() con usuario_id de otro tenant retorna HTTP 422.

    BEFORE fix: session.get(Usuario, usuario_id) finds any user regardless of tenant.
    AFTER fix: UsuarioRepository(session, tenant_id).get_by_id(usuario_id) returns None
    for cross-tenant users, so the service raises HTTP 422.
    """
    # Tenant A — actor lives here, has permission
    tenant_a = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant_a.id)
    await _grant_permission(db_session, tenant_a.id, actor.id, "facturas:gestionar")

    # Tenant B — facturador lives here (different tenant)
    tenant_b = await _make_tenant(db_session)
    facturador_b = await _make_usuario(db_session, tenant_b.id, facturador=True)

    app = _make_app(test_engine)
    token = _token(actor.id, tenant_a.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/facturas/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "usuario_id": str(facturador_b.id),  # belongs to tenant B, not tenant A
                "periodo": "2025-07",
                "detalle": "Cross-tenant attack attempt",
            },
        )

    # After the fix, cross-tenant user is not found → 422
    assert resp.status_code == 422, (
        f"Expected 422 (user from other tenant not visible), got {resp.status_code}: {resp.text}"
    )


@pytest.mark.asyncio
async def test_crear_factura_con_usuario_del_mismo_tenant_exitoso(db_session, test_engine):
    """
    1.4 TRIANGULATE: crear() con usuario_id del tenant activo y facturador=True → 201.

    Confirms the happy path still works after the fix.
    """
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
                "usuario_id": str(facturador.id),  # same tenant → should work
                "periodo": "2025-08",
                "detalle": "Honorarios agosto",
            },
        )

    assert resp.status_code == 201, (
        f"Expected 201 (same-tenant facturador), got {resp.status_code}: {resp.text}"
    )
    data = resp.json()
    assert data["usuario_id"] == str(facturador.id)
    assert data["estado"] == "pendiente"
