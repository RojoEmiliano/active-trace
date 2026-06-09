"""
tests/test_password_recovery.py — TDD tests for password recovery (forgot/reset) (C-03).

Tests:
  - forgot: generates token, persists SHA-256 hash with exp_at, used_at=null
  - forgot for non-existent email: responds 200 (no enumeration)
  - reset: validates token (not used, not expired), updates password, marks used
  - reset used token: fails
  - reset expired token: fails

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import hashlib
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
        slug=f"recovery-{uuid.uuid4().hex[:8]}",
        nombre="Recovery Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"recovery-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("OldPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    u._plain_email = email
    return u


# ---------------------------------------------------------------------------
# forgot tests — GREEN + TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_forgot_existing_email_creates_token(migrated_session, usuario):
    """GREEN: forgot for existing email creates PasswordResetToken with SHA-256 hash."""
    from app.repositories.password_reset_repo import PasswordResetRepository
    from app.services import auth_service
    from sqlalchemy import select
    from app.models.usuario import PasswordResetToken

    response = await auth_service.forgot(
        email=usuario._plain_email,
        session=migrated_session,
    )

    assert response.message  # always responds, no enumeration

    # A reset token should exist for this user
    result = await migrated_session.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == usuario.id,
            PasswordResetToken.used_at.is_(None),
        )
    )
    tokens = result.scalars().all()
    assert len(tokens) == 1
    prt = tokens[0]

    # Verify hash format (SHA-256 = 64 hex chars)
    assert len(prt.token_hash) == 64
    assert prt.used_at is None
    assert prt.expires_at > datetime.now(UTC)


@pytest.mark.asyncio
async def test_forgot_nonexistent_email_returns_200_same_as_existing(migrated_session):
    """TRIANGULATE: no-enumeration — forgot for unknown email responds same as existing."""
    from app.services import auth_service

    response = await auth_service.forgot(
        email="doesnotexist@nowhere.example",
        session=migrated_session,
    )

    # Should succeed silently — same response as for an existing email
    assert response.message


@pytest.mark.asyncio
async def test_forgot_stores_only_hash_not_plain_token(migrated_session, usuario):
    """TRIANGULATE: token_hash in DB is SHA-256, not the plain token."""
    from sqlalchemy import select
    from app.models.usuario import PasswordResetToken
    from app.services import auth_service

    await auth_service.forgot(
        email=usuario._plain_email,
        session=migrated_session,
    )

    result = await migrated_session.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == usuario.id,
        )
    )
    prt = result.scalar_one()

    # The token_hash must look like a SHA-256 hex digest (64 chars, hex only)
    assert len(prt.token_hash) == 64
    assert all(c in "0123456789abcdef" for c in prt.token_hash)


# ---------------------------------------------------------------------------
# reset tests — GREEN + TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_reset_valid_token_updates_password(migrated_session, usuario):
    """GREEN: valid reset token changes password and marks used_at."""
    import secrets
    from app.core.security import verify_password
    from app.models.usuario import PasswordResetToken
    from app.repositories.password_reset_repo import PasswordResetRepository
    from app.services import auth_service

    # Manually create a reset token
    plain_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plain_token.encode()).hexdigest()
    prt = PasswordResetToken(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    migrated_session.add(prt)
    await migrated_session.flush()

    # Reset password
    response = await auth_service.reset(
        plain_token=plain_token,
        new_password="NewSecurePass456!",
        session=migrated_session,
    )

    assert response.message

    # Reload user to verify password changed
    from app.repositories.usuario_repo import UsuarioRepository
    repo = UsuarioRepository(migrated_session, usuario.tenant_id)
    updated_user = await repo.get_by_id(usuario.id)
    assert verify_password("NewSecurePass456!", updated_user.password_hash)

    # Token is marked used
    assert prt.used_at is not None


@pytest.mark.asyncio
async def test_reset_already_used_token_fails(migrated_session, usuario):
    """TRIANGULATE: reset with already-used token raises error."""
    import secrets
    from app.models.usuario import PasswordResetToken
    from app.services import auth_service

    plain_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plain_token.encode()).hexdigest()

    # Create token already marked as used
    prt = PasswordResetToken(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
        used_at=datetime.now(UTC),  # already used
    )
    migrated_session.add(prt)
    await migrated_session.flush()

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.reset(
            plain_token=plain_token,
            new_password="NewPass!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_reset_expired_token_fails(migrated_session, usuario):
    """TRIANGULATE: reset with expired token raises error."""
    import secrets
    from app.models.usuario import PasswordResetToken
    from app.services import auth_service

    plain_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plain_token.encode()).hexdigest()

    # Create token already expired
    prt = PasswordResetToken(
        user_id=usuario.id,
        tenant_id=usuario.tenant_id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) - timedelta(minutes=1),  # expired
    )
    migrated_session.add(prt)
    await migrated_session.flush()

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.reset(
            plain_token=plain_token,
            new_password="NewPass!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_reset_invalid_token_hash_fails(migrated_session):
    """TRIANGULATE: reset with unknown token → error."""
    from app.services import auth_service

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.reset(
            plain_token="this-token-does-not-exist-at-all",
            new_password="NewPass!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 400
