"""
tests/test_impersonation_context.py — TDD tests for ImpersonationContext dependency (C-05).

Tests (Strict TDD — RED → GREEN → TRIANGULATE → REFACTOR):
  test_get_impersonation_context_sin_impersonacion
    Token without impersonated_id → ImpersonationContext(actor=user, impersonated=None)

  test_get_impersonation_context_con_impersonacion
    Token with valid impersonated_id → impersonated user loaded from DB

  test_get_current_user_no_cambia_con_impersonacion
    get_current_user with impersonation token → returns the actor, not the impersonated user

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def migrated_session(test_engine) -> AsyncSession:
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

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

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def tenant(migrated_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"imp-ctx-{uuid.uuid4().hex[:8]}",
        nombre="Impersonation Context Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("ActorPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def target_user(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"target-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TargetPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# Helper: invoke get_impersonation_context directly (simulates FastAPI injection)
# ---------------------------------------------------------------------------


async def _resolve_context(token_str: str, session: AsyncSession):
    """Invoke get_impersonation_context using a Bearer token (simulates FastAPI injection).

    Updated for fix-security-hardening (D-03): get_current_user now requires
    a Request object (to store jwt_claims in request.state), and
    get_impersonation_context reads from request.state instead of credentials.
    """
    from fastapi import Request
    from app.core.impersonation import get_impersonation_context
    from app.core.dependencies import get_current_user

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_str)

    # Build a minimal Request with Authorization header so get_current_user can read the token
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [
            (b"authorization", f"Bearer {token_str}".encode()),
        ],
    }
    req = Request(scope)

    # Resolve current_user first (normally done by FastAPI's dependency system)
    # This also sets req.state.jwt_claims
    current_user = await get_current_user(request=req, credentials=creds, session=session)

    # Then resolve the impersonation context — reads from request.state.jwt_claims
    return await get_impersonation_context(
        request=req,
        current_user=current_user,
        session=session,
    )


# ---------------------------------------------------------------------------
# RED → GREEN: context without impersonation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_impersonation_context_sin_impersonacion(migrated_session, actor, tenant):
    """GREEN: regular access token → ImpersonationContext(actor=user, impersonated=None)."""
    from app.core.security import create_access_token
    from app.core.impersonation import ImpersonationContext

    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
    )

    ctx = await _resolve_context(token, migrated_session)

    assert isinstance(ctx, ImpersonationContext)
    assert ctx.actor.id == actor.id
    assert ctx.impersonated is None
    assert ctx.is_impersonating is False
    assert ctx.impersonado_id is None


# ---------------------------------------------------------------------------
# TRIANGULATE: context with valid impersonated_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_impersonation_context_con_impersonacion(
    migrated_session, actor, target_user, tenant
):
    """TRIANGULATE: token with impersonated_id → impersonated user loaded from DB."""
    from app.core.security import create_access_token
    from app.core.impersonation import ImpersonationContext

    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
        impersonated_id=target_user.id,
    )

    ctx = await _resolve_context(token, migrated_session)

    assert isinstance(ctx, ImpersonationContext)
    assert ctx.actor.id == actor.id
    assert ctx.impersonated is not None
    assert ctx.impersonated.id == target_user.id
    assert ctx.is_impersonating is True
    assert ctx.impersonado_id == target_user.id


# ---------------------------------------------------------------------------
# TRIANGULATE: get_current_user does NOT change behavior with impersonation token
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_current_user_no_cambia_con_impersonacion(
    migrated_session, actor, target_user, tenant
):
    """TRIANGULATE: get_current_user returns actor, ignoring impersonated_id claim."""
    from fastapi import Request
    from app.core.security import create_access_token
    from app.core.dependencies import get_current_user

    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
        impersonated_id=target_user.id,  # impersonation claim present
    )

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [(b"authorization", f"Bearer {token}".encode())],
    }
    req = Request(scope)
    resolved_user = await get_current_user(request=req, credentials=creds, session=migrated_session)

    # get_current_user must return the actor (sub claim), NOT the impersonated user
    assert resolved_user.id == actor.id, (
        f"get_current_user must return the actor (id={actor.id}), "
        f"not the impersonated user (id={target_user.id})"
    )
    assert resolved_user.id != target_user.id


# ---------------------------------------------------------------------------
# TRIANGULATE: impersonated_id points to non-existent user → 403
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_impersonation_context_usuario_inexistente_retorna_403(
    migrated_session, actor, tenant
):
    """TRIANGULATE: token with non-existent impersonated_id → HTTP 403."""
    from app.core.security import create_access_token

    non_existent_id = uuid.uuid4()
    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
        impersonated_id=non_existent_id,
    )

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_context(token, migrated_session)

    assert exc_info.value.status_code == 403


# ---------------------------------------------------------------------------
# Unit tests for ImpersonationContext dataclass properties
# ---------------------------------------------------------------------------


def test_impersonation_context_is_impersonating_false():
    """Unit: is_impersonating is False when impersonated is None."""
    from app.core.impersonation import ImpersonationContext

    # Use a mock-like object (dataclass doesn't require a real Usuario)
    class FakeUser:
        id = uuid.uuid4()

    ctx = ImpersonationContext(actor=FakeUser(), impersonated=None)
    assert ctx.is_impersonating is False
    assert ctx.impersonado_id is None


def test_impersonation_context_is_impersonating_true():
    """TRIANGULATE: is_impersonating is True when impersonated is set."""
    from app.core.impersonation import ImpersonationContext

    class FakeUser:
        id = uuid.uuid4()

    actor = FakeUser()
    impersonated = FakeUser()
    ctx = ImpersonationContext(actor=actor, impersonated=impersonated)

    assert ctx.is_impersonating is True
    assert ctx.impersonado_id == impersonated.id
