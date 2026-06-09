"""
tests/test_refresh_rotation.py — TDD tests for refresh token rotation + family invalidation (C-03).

RED phase: fails until auth_service.refresh is implemented.
GREEN: rotation implemented.
TRIANGULATE: replay detection, family invalidation, expiration.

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
        slug=f"rot-test-{uuid.uuid4().hex[:8]}",
        nombre="Rotation Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def logged_in(migrated_session, tenant):
    """A user who has completed a login. Returns (user, token_pair)."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    from app.services import auth_service

    email = f"rotation-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("RotationPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    token_pair = await auth_service.login(
        email=email,
        password="RotationPass!",
        session=migrated_session,
    )
    return u, token_pair


# ---------------------------------------------------------------------------
# Rotation tests — GREEN
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_rotation_revokes_old_and_emits_new(migrated_session, logged_in):
    """GREEN: rotation revokes old jti, emits new pair with parent_jti and same family."""
    from app.core.security import decode_token
    from app.repositories.refresh_token_repo import RefreshTokenRepository
    from app.schemas.auth import TokenPair
    from app.services import auth_service

    user, token_pair = logged_in
    old_refresh = token_pair.refresh_token
    old_claims = decode_token(old_refresh)
    old_jti = uuid.UUID(old_claims["jti"])
    family_root_jti = uuid.UUID(old_claims["family_root_jti"])

    # Rotate
    new_pair = await auth_service.refresh(
        refresh_token_str=old_refresh,
        session=migrated_session,
    )

    assert isinstance(new_pair, TokenPair)
    assert new_pair.access_token
    assert new_pair.refresh_token

    # Old token is revoked
    rt_repo = RefreshTokenRepository(migrated_session)
    old_rt = await rt_repo.get_by_jti(old_jti)
    assert old_rt.revoked_at is not None

    # New token has parent_jti = old jti and same family_root_jti
    new_claims = decode_token(new_pair.refresh_token)
    new_jti = uuid.UUID(new_claims["jti"])
    assert new_claims["parent_jti"] == str(old_jti)
    assert new_claims["family_root_jti"] == str(family_root_jti)

    # New token is active in DB
    new_rt = await rt_repo.get_by_jti(new_jti)
    assert new_rt is not None
    assert new_rt.revoked_at is None
    assert new_rt.family_root_jti == family_root_jti
    assert new_rt.parent_jti == old_jti


@pytest.mark.asyncio
async def test_refresh_identity_from_token_not_request(migrated_session, logged_in, tenant):
    """TRIANGULATE: user_id and tenant_id come from verified JWT, not from request."""
    from app.core.security import decode_token
    from app.services import auth_service

    user, token_pair = logged_in

    new_pair = await auth_service.refresh(
        refresh_token_str=token_pair.refresh_token,
        session=migrated_session,
    )

    new_access_claims = decode_token(new_pair.access_token)
    assert new_access_claims["sub"] == str(user.id)
    assert new_access_claims["tenant_id"] == str(tenant.id)


# ---------------------------------------------------------------------------
# Replay detection + family invalidation — TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_replay_of_rotated_token_triggers_family_invalidation(
    migrated_session, logged_in
):
    """TRIANGULATE: replaying a revoked jti invalidates the entire family."""
    from app.repositories.refresh_token_repo import RefreshTokenRepository
    from app.services import auth_service

    user, token_pair = logged_in
    old_refresh = token_pair.refresh_token

    # Normal rotation — old_refresh is now revoked
    new_pair = await auth_service.refresh(
        refresh_token_str=old_refresh,
        session=migrated_session,
    )

    # Replay the old refresh token (already revoked)
    with pytest.raises(HTTPException) as exc_info:
        await auth_service.refresh(
            refresh_token_str=old_refresh,
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401

    # Family should be invalidated — the new token is also revoked now
    from app.core.security import decode_token
    new_claims = decode_token(new_pair.refresh_token)
    new_jti = uuid.UUID(new_claims["jti"])

    rt_repo = RefreshTokenRepository(migrated_session)
    new_rt = await rt_repo.get_by_jti(new_jti)
    assert new_rt.revoked_at is not None  # family invalidated


@pytest.mark.asyncio
async def test_after_family_invalidation_no_rotation_possible(
    migrated_session, logged_in
):
    """TRIANGULATE: after family invalidation, no token in family can rotate."""
    from app.services import auth_service

    user, token_pair = logged_in
    old_refresh = token_pair.refresh_token

    # First rotation
    new_pair = await auth_service.refresh(
        refresh_token_str=old_refresh,
        session=migrated_session,
    )
    new_refresh = new_pair.refresh_token

    # Replay old token — triggers family invalidation
    with pytest.raises(HTTPException):
        await auth_service.refresh(
            refresh_token_str=old_refresh,
            session=migrated_session,
        )

    # Attempt to use the new token (also invalidated by family invalidation)
    with pytest.raises(HTTPException) as exc_info:
        await auth_service.refresh(
            refresh_token_str=new_refresh,
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_expired_refresh_token_raises_401(migrated_session, tenant):
    """TRIANGULATE: an expired refresh token raises 401."""
    import uuid as _uuid
    from datetime import UTC, datetime, timedelta

    from jose import jwt

    from app.core.config import get_settings
    from app.services import auth_service

    settings = get_settings()

    # Create an already-expired refresh JWT
    jti = _uuid.uuid4()
    user_id = _uuid.uuid4()
    payload = {
        "sub": str(user_id),
        "tenant_id": str(_uuid.uuid4()),
        "jti": str(jti),
        "family_root_jti": str(jti),
        "parent_jti": None,
        "exp": datetime.now(UTC) - timedelta(seconds=1),  # expired
        "iat": datetime.now(UTC) - timedelta(minutes=31),
        "type": "refresh",
    }
    expired_token = jwt.encode(payload, settings.secret_key, algorithm="HS256")

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.refresh(
            refresh_token_str=expired_token,
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401
