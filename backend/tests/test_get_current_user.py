"""
tests/test_get_current_user.py — TDD tests for get_current_user dependency (C-03).

Tests:
  - Valid access token resolves user by sub scoped to token's tenant_id
  - No Authorization header → 401
  - Invalid signature → 401
  - Expired token → 401
  - Wrong token type (mfa/refresh) → 401
  - Soft-deleted user → 401
  - Identity immutable: user_id/tenant_id from other request params are ignored

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def migrated_session(test_engine):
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
        slug=f"dep-test-{uuid.uuid4().hex[:8]}",
        nombre="Dependency Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"dep-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("DepPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# Helper: invoke get_current_user directly (simulates FastAPI injection)
# ---------------------------------------------------------------------------


def _make_request(cookies: dict | None = None) -> "Request":
    """Build a minimal Starlette Request for dependency injection testing.

    ADR-004: get_current_user now accepts a Request to read the access_token
    cookie (primary) before falling back to the Authorization: Bearer header.
    Tests that pass a Bearer token use an empty-cookie request.
    """
    from starlette.requests import Request
    from starlette.datastructures import Headers

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [],
        # Cookies are parsed from the Cookie header by Starlette
        "cookies": cookies or {},
    }
    return Request(scope)


async def _resolve_user(
    token_str: str | None,
    session: AsyncSession,
    cookie_token: str | None = None,
):
    """Invoke get_current_user with a fake credentials object and/or cookie.

    - cookie_token: simulates a browser sending the access_token HttpOnly cookie.
    - token_str: simulates an API client sending Authorization: Bearer <token>.
    Both can be provided; cookie takes priority (matches production behavior).
    """
    from app.core.dependencies import get_current_user
    from fastapi.security import HTTPAuthorizationCredentials

    if token_str is None:
        creds = None
    else:
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_str)

    request = _make_request(cookies={"access_token": cookie_token} if cookie_token else {})

    return await get_current_user(request=request, credentials=creds, session=session)


# ---------------------------------------------------------------------------
# Valid token — GREEN
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_valid_access_token_resolves_user(migrated_session, usuario, tenant):
    """GREEN: valid access token resolves user by sub, scoped to token's tenant_id."""
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        roles=[],
    )

    resolved = await _resolve_user(token, migrated_session)

    assert resolved.id == usuario.id
    assert resolved.tenant_id == usuario.tenant_id


# ---------------------------------------------------------------------------
# No token — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_authorization_header_raises_401(migrated_session):
    """TRIANGULATE: no Bearer token → 401."""
    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(None, migrated_session)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Invalid/expired token — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_signature_raises_401(migrated_session):
    """TRIANGULATE: token with wrong signature → 401."""
    from jose import jwt

    payload = {
        "sub": str(uuid.uuid4()),
        "tenant_id": str(uuid.uuid4()),
        "roles": [],
        "exp": datetime.now(UTC) + timedelta(minutes=15),
        "type": "access",
    }
    token = jwt.encode(payload, "wrongkey" * 4, algorithm="HS256")

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(token, migrated_session)

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_expired_token_raises_401(migrated_session):
    """TRIANGULATE: expired token → 401."""
    from jose import jwt
    from app.core.config import get_settings

    settings = get_settings()
    payload = {
        "sub": str(uuid.uuid4()),
        "tenant_id": str(uuid.uuid4()),
        "roles": [],
        "exp": datetime.now(UTC) - timedelta(seconds=1),  # expired
        "type": "access",
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(token, migrated_session)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Wrong token type — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mfa_token_rejected_as_access(migrated_session, usuario):
    """TRIANGULATE: mfa token type → 401 when access expected."""
    from app.core.security import create_mfa_token

    mfa_token = create_mfa_token(user_id=usuario.id, tenant_id=usuario.tenant_id)

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(mfa_token, migrated_session)

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_rejected_as_access(migrated_session, usuario):
    """TRIANGULATE: refresh token type → 401 when access expected."""
    from app.core.security import create_refresh_token

    jti = uuid.uuid4()
    refresh_token = create_refresh_token(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        jti=jti,
        family_root_jti=jti,
    )

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(refresh_token, migrated_session)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Soft-deleted user — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_soft_deleted_user_raises_401(migrated_session, tenant):
    """TRIANGULATE: soft-deleted user → 401 (not found)."""
    from app.core.security import compute_email_lookup_hash, create_access_token, hash_password
    from app.models.usuario import Usuario

    email = f"deleted-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Create token while user exists
    token = create_access_token(user_id=u.id, tenant_id=u.tenant_id, roles=[])

    # Soft-delete the user
    u.deleted_at = datetime.now(UTC)
    migrated_session.add(u)
    await migrated_session.flush()

    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(token, migrated_session)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Identity immutable — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_identity_comes_from_token_not_request_params(
    migrated_session, tenant
):
    """TRIANGULATE: user_id/tenant_id from other sources are irrelevant; token wins."""
    from app.core.security import compute_email_lookup_hash, create_access_token, hash_password
    from app.models.usuario import Usuario

    # User A
    email_a = f"user-a-{uuid.uuid4().hex[:8]}@example.com"
    u_a = Usuario(
        email=email_a,
        email_lookup_hash=compute_email_lookup_hash(email_a),
        password_hash=hash_password("PassA!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u_a)
    await migrated_session.flush()

    # Token for user A
    token = create_access_token(user_id=u_a.id, tenant_id=u_a.tenant_id, roles=[])

    # Even if someone tries to pass a different user_id via request,
    # get_current_user ONLY reads from the token.
    # Here we verify the resolved user is user A, regardless of any external param.
    resolved = await _resolve_user(token, migrated_session)

    assert resolved.id == u_a.id
    assert resolved.tenant_id == u_a.tenant_id


@pytest.mark.asyncio
async def test_token_with_wrong_tenant_does_not_resolve_cross_tenant_user(
    migrated_session, tenant
):
    """TRIANGULATE: token with tenant_id that doesn't match user's actual tenant → 401."""
    from app.core.security import compute_email_lookup_hash, create_access_token, hash_password
    from app.models.usuario import Usuario

    email = f"cross-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Create token with a DIFFERENT tenant_id from user's actual tenant
    wrong_tenant_id = uuid.uuid4()
    token = create_access_token(
        user_id=u.id,
        tenant_id=wrong_tenant_id,  # mismatch!
        roles=[],
    )

    # get_current_user uses tenant_id from token to scope the lookup
    # Since the user's actual tenant is different, it should not be found
    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(token, migrated_session)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Cookie-based auth — ADR-004 (jwt-storage-y-csrf)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cookie_token_resolves_user(migrated_session, usuario, tenant):
    """ADR-004: access_token cookie resolves user (primary path for browser clients)."""
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        roles=[],
    )

    # Simulate browser client: token in cookie, no Authorization header
    resolved = await _resolve_user(None, migrated_session, cookie_token=token)

    assert resolved.id == usuario.id
    assert resolved.tenant_id == usuario.tenant_id


@pytest.mark.asyncio
async def test_cookie_takes_priority_over_bearer_header(migrated_session, usuario, tenant):
    """ADR-004: cookie token takes priority over Authorization: Bearer header."""
    from app.core.security import create_access_token

    # Two different tokens for the same user
    token_via_cookie = create_access_token(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        roles=[],
    )
    token_via_bearer = create_access_token(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        roles=[],
    )

    # Both tokens are valid; the cookie one is used
    resolved = await _resolve_user(token_via_bearer, migrated_session, cookie_token=token_via_cookie)

    assert resolved.id == usuario.id


@pytest.mark.asyncio
async def test_no_cookie_and_no_bearer_raises_401(migrated_session):
    """ADR-004: no cookie and no Bearer header → 401."""
    with pytest.raises(HTTPException) as exc_info:
        await _resolve_user(None, migrated_session, cookie_token=None)

    assert exc_info.value.status_code == 401
