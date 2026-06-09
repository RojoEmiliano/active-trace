"""
tests/test_impersonacion_router.py — E2E tests for impersonation endpoints (C-05).

Tests (Strict TDD — RED → GREEN → TRIANGULATE → REFACTOR):
  test_impersonar_exitoso_retorna_token_con_claim
  test_impersonar_sin_permiso_retorna_403
  test_impersonar_otro_tenant_retorna_404
  test_impersonar_usuario_inexistente_retorna_404
  test_impersonar_self_retorna_422
  test_impersonar_registra_audit_iniciar
  test_finalizar_retorna_token_limpio
  test_finalizar_registra_audit_finalizar
  test_finalizar_sin_impersonacion_activa_es_noop

Uses httpx AsyncClient against the real FastAPI app with a real PostgreSQL database.
Requires DATABASE_URL_TEST to be set.
"""
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    """Create all tables before each test, drop after."""
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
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


def _make_app(test_engine) -> object:
    """Return the real FastAPI app with DB overridden to the test engine."""
    from app.main import create_app
    from app.core.database import get_db

    app = create_app()

    async def override_db():
        factory = async_sessionmaker(
            bind=test_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    return app


async def _make_tenant(session: AsyncSession):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"imp-e2e-{uuid.uuid4().hex[:8]}",
        nombre="Impersonation E2E Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
    return t


async def _make_user(session: AsyncSession, tenant_id: uuid.UUID):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"imp-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TestPass123!"),
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def _grant_impersonacion_permission(
    session: AsyncSession,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> None:
    """Grant impersonacion:usar permission to a user via the RBAC tables."""
    from app.models.permiso import Permiso
    from app.models.rol import Rol, RolPermiso
    from app.models.usuario_rol import UsuarioRol

    # Create or find the impersonacion:usar permission
    from sqlalchemy import select as _select

    stmt = _select(Permiso).where(Permiso.nombre == "impersonacion:usar")
    result = await session.execute(stmt)
    permiso = result.scalar_one_or_none()

    if permiso is None:
        permiso = Permiso(nombre="impersonacion:usar")
        session.add(permiso)
        await session.flush()

    # Create a role for this user
    rol = Rol(tenant_id=tenant_id, nombre=f"ADMIN_TEST_{uuid.uuid4().hex[:6]}")
    session.add(rol)
    await session.flush()

    # Assign permission to role
    rp = RolPermiso(rol_id=rol.id, permiso_id=permiso.id)
    session.add(rp)
    await session.flush()

    # Assign role to user
    ur = UsuarioRol(usuario_id=user_id, rol_id=rol.id)
    session.add(ur)
    await session.flush()

    # C-07: also create Asignacion — get_permisos_efectivos reads from Asignacion
    from app.models.asignacion import Asignacion
    from datetime import date
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=user_id,
        rol_id=rol.id,
        desde=date.today(),
        comisiones=[],
    )
    session.add(a)
    await session.flush()


def _access_token(user_id: uuid.UUID, tenant_id: uuid.UUID, impersonated_id=None) -> str:
    from app.core.security import create_access_token

    return create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=[],
        impersonated_id=impersonated_id,
    )


def _decode_access_token(token: str) -> dict:
    from app.core.config import get_settings

    settings = get_settings()
    return jwt.decode(token, settings.secret_key, algorithms=["HS256"])


# ---------------------------------------------------------------------------
# RED → GREEN: successful impersonation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_exitoso_retorna_token_con_claim(db_session, test_engine):
    """GREEN: ADMIN with impersonacion:usar impersonates a user → token has impersonated_id."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    target = await _make_user(db_session, tenant.id)

    await _grant_impersonacion_permission(db_session, actor.id, tenant.id)
    await db_session.commit()

    actor_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{target.id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "access_token" in body
    assert body.get("token_type") == "bearer"
    assert "refresh_token" not in body  # D-04: no refresh token for impersonation

    # Verify the token claims
    claims = _decode_access_token(body["access_token"])
    assert claims["sub"] == str(actor.id), "sub must be the actor, not the impersonated user"
    assert "impersonated_id" in claims, "Token must contain impersonated_id claim"
    assert claims["impersonated_id"] == str(target.id)


# ---------------------------------------------------------------------------
# TRIANGULATE: missing permission → 403
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_sin_permiso_retorna_403(db_session, test_engine):
    """TRIANGULATE: user without impersonacion:usar → 403."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    target = await _make_user(db_session, tenant.id)
    await db_session.commit()

    # No permission granted to actor
    actor_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{target.id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# TRIANGULATE: target from another tenant → 404
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_otro_tenant_retorna_404(db_session, test_engine):
    """TRIANGULATE: target belongs to a different tenant → 404."""
    from app.models.tenant import Tenant, TenantEstado

    tenant_a = await _make_tenant(db_session)
    tenant_b = Tenant(
        slug=f"other-tenant-{uuid.uuid4().hex[:8]}",
        nombre="Other Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(tenant_b)
    await db_session.commit()

    actor = await _make_user(db_session, tenant_a.id)
    target_other_tenant = await _make_user(db_session, tenant_b.id)

    await _grant_impersonacion_permission(db_session, actor.id, tenant_a.id)
    await db_session.commit()

    actor_token = _access_token(actor.id, tenant_a.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{target_other_tenant.id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    # The tenant-scoped lookup returns None → 404 (same as non-existent)
    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# TRIANGULATE: target does not exist → 404
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_usuario_inexistente_retorna_404(db_session, test_engine):
    """TRIANGULATE: non-existent target_id → 404."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    await _grant_impersonacion_permission(db_session, actor.id, tenant.id)
    await db_session.commit()

    non_existent_id = uuid.uuid4()
    actor_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{non_existent_id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# TRIANGULATE: self-impersonation → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_self_retorna_422(db_session, test_engine):
    """TRIANGULATE: target_id == actor.id → 422 (self-impersonation not allowed)."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    await _grant_impersonacion_permission(db_session, actor.id, tenant.id)
    await db_session.commit()

    actor_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{actor.id}",  # self
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# TRIANGULATE: audit log entry created on impersonation start
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonar_registra_audit_iniciar(db_session, test_engine):
    """TRIANGULATE: successful impersonation creates IMPERSONACION_INICIAR in audit_log."""
    from app.models.audit_log import AuditLog

    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    target = await _make_user(db_session, tenant.id)

    await _grant_impersonacion_permission(db_session, actor.id, tenant.id)
    await db_session.commit()

    actor_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            f"/api/auth/impersonar/{target.id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )

    assert resp.status_code == 200

    # Verify audit log entry
    stmt = select(AuditLog).where(
        AuditLog.actor_id == actor.id,
        AuditLog.accion == "IMPERSONACION_INICIAR",
    )
    result = await db_session.execute(stmt)
    log_entry = result.scalar_one_or_none()

    assert log_entry is not None, "IMPERSONACION_INICIAR must be recorded in audit_log"
    assert log_entry.actor_id == actor.id
    assert log_entry.tenant_id == tenant.id
    assert log_entry.impersonado_id == target.id
    assert log_entry.detalle is not None
    assert str(target.id) in log_entry.detalle.get("impersonado_id", "")


# ---------------------------------------------------------------------------
# TRIANGULATE: finalizar returns clean token (no impersonated_id)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_finalizar_retorna_token_limpio(db_session, test_engine):
    """GREEN: finalizar with impersonation token → new token without impersonated_id."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    target = await _make_user(db_session, tenant.id)
    await db_session.commit()

    # Token with impersonated_id claim
    imp_token = _access_token(actor.id, tenant.id, impersonated_id=target.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            "/api/auth/impersonar/finalizar",
            headers={"Authorization": f"Bearer {imp_token}"},
        )

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "access_token" in body
    assert body.get("token_type") == "bearer"

    # Verify the returned token has no impersonated_id
    claims = _decode_access_token(body["access_token"])
    assert "impersonated_id" not in claims, "Clean token must not contain impersonated_id"
    assert claims["sub"] == str(actor.id)


# ---------------------------------------------------------------------------
# TRIANGULATE: finalizar creates audit entry
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_finalizar_registra_audit_finalizar(db_session, test_engine):
    """TRIANGULATE: finalizar with active impersonation creates IMPERSONACION_FINALIZAR."""
    from app.models.audit_log import AuditLog

    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    target = await _make_user(db_session, tenant.id)
    await db_session.commit()

    # Token with impersonated_id
    imp_token = _access_token(actor.id, tenant.id, impersonated_id=target.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            "/api/auth/impersonar/finalizar",
            headers={"Authorization": f"Bearer {imp_token}"},
        )

    assert resp.status_code == 200

    # Verify audit log
    stmt = select(AuditLog).where(
        AuditLog.actor_id == actor.id,
        AuditLog.accion == "IMPERSONACION_FINALIZAR",
    )
    result = await db_session.execute(stmt)
    log_entry = result.scalar_one_or_none()

    assert log_entry is not None, "IMPERSONACION_FINALIZAR must be in audit_log"
    assert log_entry.actor_id == actor.id
    assert log_entry.impersonado_id == target.id


# ---------------------------------------------------------------------------
# TRIANGULATE: finalizar without active impersonation is no-op
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_finalizar_sin_impersonacion_activa_es_noop(db_session, test_engine):
    """TRIANGULATE: finalizar with regular token (no impersonated_id) → 200, clean token."""
    from app.models.audit_log import AuditLog

    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    await db_session.commit()

    # Regular token (no impersonated_id)
    regular_token = _access_token(actor.id, tenant.id)
    app = _make_app(test_engine)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        resp = await client.post(
            "/api/auth/impersonar/finalizar",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "access_token" in body

    # No audit entry should be created for a no-op finalizar
    stmt = select(AuditLog).where(
        AuditLog.actor_id == actor.id,
        AuditLog.accion == "IMPERSONACION_FINALIZAR",
    )
    result = await db_session.execute(stmt)
    log_entry = result.scalar_one_or_none()

    # No audit log for no-op (no active impersonation)
    assert log_entry is None, (
        "IMPERSONACION_FINALIZAR should NOT be logged when no impersonation was active"
    )

    # Token should be clean
    claims = _decode_access_token(body["access_token"])
    assert "impersonated_id" not in claims
