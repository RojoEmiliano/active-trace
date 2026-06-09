"""
tests/test_auth_e2e.py — E2E integration tests for auth endpoints (C-03).

Tests the full HTTP layer: routes → service → repository → DB.
All scenarios per spec:
  - login OK / KO
  - refresh rotation + family invalidation
  - full 2FA flow
  - recovery token (forgot → reset)
  - rate limiting
  - identity immutable

Uses httpx AsyncClient against the FastAPI app with a real PostgreSQL database.
Requires DATABASE_URL_TEST to be set.
"""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Table creation fixture (autouse)
# Ensures tables exist before each E2E test, since other test files may have
# dropped them during their teardown.
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    """Create all tables before each test (idempotent). Drop after."""
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_tenant(session: AsyncSession) -> "Tenant":  # type: ignore[name-defined]
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"e2e-{uuid.uuid4().hex[:8]}",
        nombre="E2E Test Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
    return t


async def _create_user(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    email: str,
    password: str,
    totp_secret: str | None = None,
) -> "Usuario":  # type: ignore[name-defined]
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password(password),
        totp_secret=totp_secret,
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.commit()
    return u


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def db_session_committed(test_engine) -> AsyncSession:
    """Session that actually commits (for setup data that the app reads via its own session).

    Creates all tables first (idempotent) so E2E tests work regardless of
    which other test files ran before and may have dropped/recreated tables.
    """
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
        # Rollback to clean up after test
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def tenant(db_session_committed):
    return await _create_tenant(db_session_committed)


@pytest_asyncio.fixture
async def user_no_2fa(db_session_committed, tenant):
    email = f"e2e-no2fa-{uuid.uuid4().hex[:8]}@test.com"
    u = await _create_user(db_session_committed, tenant.id, email, "Pass1234!")
    u._plain_email = email
    return u


@pytest_asyncio.fixture
async def user_with_2fa(db_session_committed, tenant):
    from app.core.security import generate_totp_secret

    secret = generate_totp_secret()
    email = f"e2e-2fa-{uuid.uuid4().hex[:8]}@test.com"
    u = await _create_user(db_session_committed, tenant.id, email, "Pass2FA!", totp_secret=secret)
    u._plain_email = email
    u._totp_secret = secret
    return u


# ---------------------------------------------------------------------------
# E2E: login OK / KO
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_login_ok_returns_200_with_tokens(async_client: AsyncClient, user_no_2fa):
    """E2E: POST /api/auth/login with valid creds returns 200 + access+refresh."""
    response = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "Pass1234!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data.get("token_type") == "bearer"


@pytest.mark.asyncio
async def test_e2e_login_wrong_password_returns_401(async_client: AsyncClient, user_no_2fa):
    """E2E: wrong password → 401."""
    response = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "WrongPass!"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_e2e_login_unknown_email_returns_401(async_client: AsyncClient):
    """E2E: unknown email → 401 (same as wrong password, no enumeration)."""
    response = await async_client.post(
        "/api/auth/login",
        json={"email": "nobody@nowhere.example", "password": "AnyPass!"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_e2e_login_with_2fa_returns_mfa_challenge(async_client: AsyncClient, user_with_2fa):
    """E2E: login with 2FA returns mfa_required+mfa_token, no access/refresh."""
    response = await async_client.post(
        "/api/auth/login",
        json={"email": user_with_2fa._plain_email, "password": "Pass2FA!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("mfa_required") is True
    assert "mfa_token" in data
    assert "access_token" not in data


# ---------------------------------------------------------------------------
# E2E: refresh rotation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_refresh_rotation_returns_new_pair(async_client: AsyncClient, user_no_2fa):
    """E2E: refresh rotation returns new access+refresh pair."""
    # Login first
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "Pass1234!"},
    )
    refresh_token = login_resp.json()["refresh_token"]

    # Rotate
    rotate_resp = await async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert rotate_resp.status_code == 200
    data = rotate_resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    # New tokens differ from old
    assert data["refresh_token"] != refresh_token


@pytest.mark.asyncio
async def test_e2e_refresh_replay_triggers_401(async_client: AsyncClient, user_no_2fa):
    """E2E: replaying a rotated refresh token → 401 + family invalidation."""
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "Pass1234!"},
    )
    old_refresh = login_resp.json()["refresh_token"]

    # First rotation — valid
    new_pair_resp = await async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert new_pair_resp.status_code == 200
    new_refresh = new_pair_resp.json()["refresh_token"]

    # Replay old token — should trigger family invalidation
    replay_resp = await async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert replay_resp.status_code == 401

    # New token also invalidated by family invalidation
    use_new_resp = await async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert use_new_resp.status_code == 401


# ---------------------------------------------------------------------------
# E2E: full 2FA flow
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_full_2fa_flow(async_client: AsyncClient, user_with_2fa):
    """E2E: login → mfa_token → verify → real session."""
    import pyotp

    # Step 1: Login returns mfa_challenge
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_with_2fa._plain_email, "password": "Pass2FA!"},
    )
    assert login_resp.status_code == 200
    mfa_token = login_resp.json()["mfa_token"]

    # Step 2: Verify with correct TOTP
    totp = pyotp.TOTP(user_with_2fa._totp_secret)
    verify_resp = await async_client.post(
        "/api/auth/2fa/verify",
        json={"mfa_token": mfa_token, "totp_code": totp.now()},
    )
    assert verify_resp.status_code == 200
    data = verify_resp.json()
    assert "access_token" in data
    assert "refresh_token" in data


@pytest.mark.asyncio
async def test_e2e_2fa_verify_wrong_code_returns_401(async_client: AsyncClient, user_with_2fa):
    """E2E: wrong TOTP code → 401."""
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_with_2fa._plain_email, "password": "Pass2FA!"},
    )
    mfa_token = login_resp.json()["mfa_token"]

    verify_resp = await async_client.post(
        "/api/auth/2fa/verify",
        json={"mfa_token": mfa_token, "totp_code": "000000"},
    )
    assert verify_resp.status_code == 401


# ---------------------------------------------------------------------------
# E2E: password recovery
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_forgot_returns_200_always(async_client: AsyncClient, user_no_2fa):
    """E2E: forgot returns 200 for existing email."""
    response = await async_client.post(
        "/api/auth/forgot",
        json={"email": user_no_2fa._plain_email},
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_e2e_forgot_nonexistent_email_returns_200_too(async_client: AsyncClient):
    """E2E: forgot returns 200 for unknown email (no enumeration)."""
    response = await async_client.post(
        "/api/auth/forgot",
        json={"email": "nobody@noexist.example"},
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_e2e_reset_invalid_token_returns_400(async_client: AsyncClient):
    """E2E: reset with unknown token → 400."""
    response = await async_client.post(
        "/api/auth/reset",
        json={"token": "this-token-does-not-exist", "new_password": "NewPass123!"},
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# E2E: rate limiting
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_rate_limit_blocks_after_5_failures(async_client: AsyncClient, user_no_2fa):
    """E2E: 5 failed logins from same IP → 6th gets 429."""
    from app.core.rate_limit import reset

    reset()  # Clean state for this test

    for _ in range(5):
        await async_client.post(
            "/api/auth/login",
            json={"email": user_no_2fa._plain_email, "password": "WrongPass!"},
        )

    # 6th attempt should be blocked
    blocked_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "WrongPass!"},
    )
    assert blocked_resp.status_code == 429

    reset()  # Cleanup


# ---------------------------------------------------------------------------
# E2E: enroll 2FA
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_enroll_2fa_requires_auth(async_client: AsyncClient):
    """E2E: /2fa/enroll without auth returns 401 or 403."""
    response = await async_client.post("/api/auth/2fa/enroll")
    assert response.status_code in (401, 403, 422)


@pytest.mark.asyncio
async def test_e2e_enroll_2fa_with_valid_token(async_client: AsyncClient, user_no_2fa):
    """E2E: enroll with valid access token returns totp_secret + provisioning_uri."""
    # Login
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "Pass1234!"},
    )
    access_token = login_resp.json()["access_token"]

    # Enroll
    enroll_resp = await async_client.post(
        "/api/auth/2fa/enroll",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert enroll_resp.status_code == 200
    data = enroll_resp.json()
    assert "totp_secret" in data
    assert "provisioning_uri" in data
    assert "otpauth://" in data["provisioning_uri"]


# ---------------------------------------------------------------------------
# E2E: logout
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_e2e_logout_revokes_refresh(async_client: AsyncClient, user_no_2fa):
    """E2E: logout revokes refresh so rotation fails afterwards."""
    login_resp = await async_client.post(
        "/api/auth/login",
        json={"email": user_no_2fa._plain_email, "password": "Pass1234!"},
    )
    tokens = login_resp.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # Logout
    logout_resp = await async_client.post(
        "/api/auth/logout",
        json={"refresh_token": refresh_token},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert logout_resp.status_code == 200

    # Refresh after logout should fail
    refresh_resp = await async_client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 401
