"""
tests/test_2fa.py — TDD tests for 2FA TOTP enroll + gate + verify (C-03).

Tests:
  - enroll_2fa: generates secret and provisioning URI, persists secret encrypted
  - login with 2FA active: returns mfa_token (no session)
  - verify_2fa: validates mfa_token + TOTP code, emits real session

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid
from datetime import UTC, datetime, timedelta

import pyotp
import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import text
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
        slug=f"2fa-test-{uuid.uuid4().hex[:8]}",
        nombre="2FA Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    """A user without 2FA."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TestPass2FA!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    u._plain_email = email
    return u


# ---------------------------------------------------------------------------
# Enroll 2FA — GREEN
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_enroll_2fa_returns_secret_and_uri(migrated_session, usuario):
    """GREEN: enroll generates totp_secret and provisioning URI."""
    from app.schemas.auth import Enroll2FAResponse
    from app.services import auth_service

    response = await auth_service.enroll_2fa(
        user=usuario,
        session=migrated_session,
    )

    assert isinstance(response, Enroll2FAResponse)
    assert response.totp_secret
    assert "otpauth://" in response.provisioning_uri


@pytest.mark.asyncio
async def test_enroll_2fa_persists_secret_encrypted(migrated_session, usuario):
    """GREEN + TRIANGULATE: totp_secret is persisted encrypted in DB."""
    from app.services import auth_service

    response = await auth_service.enroll_2fa(
        user=usuario,
        session=migrated_session,
    )

    # Verify the secret is stored encrypted (ciphertext != plain)
    result = await migrated_session.execute(
        text("SELECT totp_secret FROM usuarios WHERE id = :id"),
        {"id": str(usuario.id)},
    )
    raw_secret = result.scalar_one()

    # The stored value should be ciphertext (base64), not the plain secret
    assert raw_secret != response.totp_secret
    # The plain secret should NOT appear in the stored ciphertext
    assert response.totp_secret not in raw_secret


@pytest.mark.asyncio
async def test_enroll_2fa_updates_user_totp_secret(migrated_session, usuario):
    """GREEN: after enroll, user.totp_secret is set."""
    from app.services import auth_service

    assert usuario.totp_secret is None  # initially no 2FA

    await auth_service.enroll_2fa(user=usuario, session=migrated_session)

    assert usuario.totp_secret is not None


# ---------------------------------------------------------------------------
# Login with 2FA — 8.3
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_with_2fa_active_returns_mfa_challenge_not_session(
    migrated_session, tenant
):
    """8.3 RED→GREEN: login with 2FA active returns mfa_required + mfa_token."""
    from app.core.security import compute_email_lookup_hash, generate_totp_secret, hash_password
    from app.models.usuario import Usuario
    from app.schemas.auth import MfaChallengeResponse, TokenPair
    from app.services import auth_service

    email = f"has2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass2FA!"),
        totp_secret=generate_totp_secret(),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    result = await auth_service.login(
        email=email,
        password="Pass2FA!",
        session=migrated_session,
    )

    # Must return MFA challenge, NOT a real session
    assert isinstance(result, MfaChallengeResponse)
    assert result.mfa_required is True
    assert result.mfa_token
    assert not isinstance(result, TokenPair)


@pytest.mark.asyncio
async def test_mfa_token_is_type_mfa_not_access(migrated_session, tenant):
    """8.3 TRIANGULATE: mfa_token type is 'mfa', not 'access'."""
    from app.core.security import (
        compute_email_lookup_hash,
        decode_token,
        generate_totp_secret,
        hash_password,
    )
    from app.models.usuario import Usuario
    from app.services import auth_service

    email = f"mfatype-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        totp_secret=generate_totp_secret(),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    result = await auth_service.login(
        email=email,
        password="Pass!",
        session=migrated_session,
    )

    claims = decode_token(result.mfa_token)
    assert claims["type"] == "mfa"
    assert claims.get("mfa_pending") is True


# ---------------------------------------------------------------------------
# verify_2fa — 8.4, 8.5, 8.6
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_verify_2fa_correct_code_emits_real_session(migrated_session, tenant):
    """8.4 RED→GREEN: correct mfa_token + TOTP code emits access+refresh pair."""
    from app.core.security import (
        compute_email_lookup_hash,
        create_mfa_token,
        generate_totp_secret,
        hash_password,
    )
    from app.models.usuario import Usuario
    from app.schemas.auth import TokenPair
    from app.services import auth_service

    secret = generate_totp_secret()
    email = f"verify2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        totp_secret=secret,
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Create mfa_token
    mfa_token = create_mfa_token(user_id=u.id, tenant_id=u.tenant_id)

    # Generate valid TOTP code
    totp = pyotp.TOTP(secret)
    valid_code = totp.now()

    result = await auth_service.verify_2fa(
        mfa_token_str=mfa_token,
        totp_code=valid_code,
        session=migrated_session,
    )

    assert isinstance(result, TokenPair)
    assert result.access_token
    assert result.refresh_token


@pytest.mark.asyncio
async def test_verify_2fa_wrong_code_raises_401(migrated_session, tenant):
    """8.5 TRIANGULATE: wrong TOTP code → 401, no session."""
    from app.core.security import (
        compute_email_lookup_hash,
        create_mfa_token,
        generate_totp_secret,
        hash_password,
    )
    from app.models.usuario import Usuario
    from app.services import auth_service

    secret = generate_totp_secret()
    email = f"wrongcode-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        totp_secret=secret,
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    mfa_token = create_mfa_token(user_id=u.id, tenant_id=u.tenant_id)

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.verify_2fa(
            mfa_token_str=mfa_token,
            totp_code="000000",  # wrong code
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_verify_2fa_expired_mfa_token_raises_401(migrated_session, tenant):
    """8.5 TRIANGULATE: expired mfa_token → 401."""
    from jose import jwt

    from app.core.config import get_settings
    from app.services import auth_service

    settings = get_settings()
    payload = {
        "sub": str(uuid.uuid4()),
        "tenant_id": str(uuid.uuid4()),
        "mfa_pending": True,
        "exp": datetime.now(UTC) - timedelta(seconds=1),  # expired
        "iat": datetime.now(UTC) - timedelta(minutes=6),
        "type": "mfa",
    }
    expired_token = jwt.encode(payload, settings.secret_key, algorithm="HS256")

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.verify_2fa(
            mfa_token_str=expired_token,
            totp_code="123456",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_totp_secret_stored_encrypted_not_plaintext(migrated_session, tenant):
    """8.6 TRIANGULATE: totp_secret in DB is ciphertext, not the plain secret."""
    from app.core.security import (
        compute_email_lookup_hash,
        generate_totp_secret,
        hash_password,
    )
    from app.models.usuario import Usuario

    plain_secret = generate_totp_secret()
    email = f"enc2fa-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        totp_secret=plain_secret,
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Inspect raw DB value
    result = await migrated_session.execute(
        text("SELECT totp_secret FROM usuarios WHERE id = :id"),
        {"id": str(u.id)},
    )
    raw_stored = result.scalar_one()

    # The plain secret must NOT appear as-is in storage
    assert raw_stored != plain_secret
    # The ORM decrypts it back correctly
    assert u.totp_secret == plain_secret
