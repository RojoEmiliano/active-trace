"""
tests/test_auth_login.py — TDD tests for auth_service.login + logout (C-03).

RED phase: fails until auth_service is implemented.
GREEN: login and logout implemented.
TRIANGULATE: security edge cases.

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
        slug=f"login-test-{uuid.uuid4().hex[:8]}",
        nombre="Login Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario_no_2fa(migrated_session, tenant):
    """A user without 2FA."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"no2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("CorrectPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    # Store the plain email for test use
    u._plain_email = email
    return u


@pytest_asyncio.fixture
async def usuario_with_2fa(migrated_session, tenant):
    """A user with 2FA active (totp_secret set)."""
    from app.core.security import (
        compute_email_lookup_hash,
        generate_totp_secret,
        hash_password,
    )
    from app.models.usuario import Usuario

    email = f"with2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("CorrectPass123!"),
        totp_secret=generate_totp_secret(),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    u._plain_email = email
    return u


# ---------------------------------------------------------------------------
# Login tests — GREEN
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_no_2fa_returns_token_pair(migrated_session, usuario_no_2fa):
    """GREEN: login without 2FA returns access+refresh and creates family."""
    from app.repositories.refresh_token_repo import RefreshTokenRepository
    from app.schemas.auth import TokenPair
    from app.services import auth_service

    result = await auth_service.login(
        email=usuario_no_2fa._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )

    assert isinstance(result, TokenPair)
    assert result.access_token
    assert result.refresh_token

    # Verify refresh token family was created in DB
    from app.core.security import decode_token
    claims = decode_token(result.refresh_token)
    jti = uuid.UUID(claims["jti"])

    rt_repo = RefreshTokenRepository(migrated_session)
    rt = await rt_repo.get_by_jti(jti)
    assert rt is not None
    assert rt.revoked_at is None
    assert rt.family_root_jti == jti  # root of new family


@pytest.mark.asyncio
async def test_login_with_2fa_returns_mfa_challenge(migrated_session, usuario_with_2fa):
    """GREEN: login with 2FA active returns mfa_required=True + mfa_token, no session."""
    from app.schemas.auth import MfaChallengeResponse
    from app.services import auth_service

    result = await auth_service.login(
        email=usuario_with_2fa._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )

    assert isinstance(result, MfaChallengeResponse)
    assert result.mfa_required is True
    assert result.mfa_token


@pytest.mark.asyncio
async def test_login_access_token_has_correct_tenant(migrated_session, usuario_no_2fa, tenant):
    """TRIANGULATE: tenant_id in token comes from user record, not the request."""
    from app.core.security import decode_token
    from app.services import auth_service

    result = await auth_service.login(
        email=usuario_no_2fa._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )

    claims = decode_token(result.access_token)
    # tenant_id must match the user's actual tenant, not any request parameter
    assert claims["tenant_id"] == str(tenant.id)
    assert claims["sub"] == str(usuario_no_2fa.id)


# ---------------------------------------------------------------------------
# Login tests — TRIANGULATE KO
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_wrong_password_raises_401(migrated_session, usuario_no_2fa):
    """TRIANGULATE: wrong password → 401 generic."""
    from app.services import auth_service

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.login(
            email=usuario_no_2fa._plain_email,
            password="WrongPassword!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401
    # Generic message — no enumeration
    assert "credentials" in exc_info.value.detail.lower() or "invalid" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_login_unknown_email_raises_401(migrated_session):
    """TRIANGULATE: non-existent email → 401 generic (same as wrong password)."""
    from app.services import auth_service

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.login(
            email="nonexistent@example.com",
            password="AnyPassword!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_login_error_messages_are_generic(migrated_session, usuario_no_2fa):
    """TRIANGULATE: unknown email and wrong password return same detail (no enumeration)."""
    from app.services import auth_service

    # Wrong password for existing user
    with pytest.raises(HTTPException) as exc1:
        await auth_service.login(
            email=usuario_no_2fa._plain_email,
            password="WrongPassword!",
            session=migrated_session,
        )

    # Non-existent email
    with pytest.raises(HTTPException) as exc2:
        await auth_service.login(
            email="doesnotexist@example.com",
            password="AnyPassword!",
            session=migrated_session,
        )

    # Both should return same status and same generic message
    assert exc1.value.status_code == exc2.value.status_code == 401
    assert exc1.value.detail == exc2.value.detail


# ---------------------------------------------------------------------------
# Logout tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(migrated_session, usuario_no_2fa):
    """GREEN: logout revokes the refresh token."""
    from app.core.security import decode_token
    from app.repositories.refresh_token_repo import RefreshTokenRepository
    from app.services import auth_service

    # Login to get a refresh token
    result = await auth_service.login(
        email=usuario_no_2fa._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )
    refresh_token = result.refresh_token

    # Logout
    response = await auth_service.logout(
        refresh_token_str=refresh_token,
        session=migrated_session,
    )
    assert response.message

    # Verify revoked
    claims = decode_token(refresh_token)
    jti = uuid.UUID(claims["jti"])
    rt_repo = RefreshTokenRepository(migrated_session)
    rt = await rt_repo.get_by_jti(jti)
    assert rt.revoked_at is not None


@pytest.mark.asyncio
async def test_logout_revoked_token_cannot_refresh(migrated_session, usuario_no_2fa):
    """TRIANGULATE: after logout, the refresh token cannot be rotated."""
    from app.services import auth_service

    result = await auth_service.login(
        email=usuario_no_2fa._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )
    refresh_token = result.refresh_token

    await auth_service.logout(
        refresh_token_str=refresh_token,
        session=migrated_session,
    )

    # Attempt to refresh with the revoked token → should fail
    with pytest.raises(HTTPException) as exc_info:
        await auth_service.refresh(
            refresh_token_str=refresh_token,
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401
