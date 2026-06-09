"""
tests/test_repositories_auth.py — TDD tests for auth repositories (C-03).

Covers:
  - UsuarioRepository: get_by_email_lookup_hash, get_by_id (tenant-scoped), save
  - RefreshTokenRepository: create, get_by_jti, revoke, revoke_family
  - PasswordResetRepository: create, get_by_token_hash, mark_used

All tests use real PostgreSQL (no mocks). Requires DATABASE_URL_TEST to be set.
"""
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def migrated_session(test_engine):
    """Session against a DB with the 002 migration applied.

    Creates all tables (idempotent) before each test so tests are independent
    of migration state, then drops them afterwards for isolation.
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
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def tenant(migrated_session):
    """Create a Tenant for FK references."""
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"repo-test-{uuid.uuid4().hex[:8]}",
        nombre="Repo Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    """Create a Usuario for FK references in token tests."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"repo-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TestPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# UsuarioRepository tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_usuario_repo_get_by_email_lookup_hash(migrated_session, tenant):
    """GREEN: lookup by email_lookup_hash finds the user globally."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    from app.repositories.usuario_repo import UsuarioRepository

    email = f"lookup-{uuid.uuid4().hex[:8]}@example.com"
    lookup_hash = compute_email_lookup_hash(email)

    u = Usuario(
        email=email,
        email_lookup_hash=lookup_hash,
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Use zero-UUID tenant (global lookup bypasses tenant scope)
    repo = UsuarioRepository(migrated_session, uuid.UUID(int=0))
    found = await repo.get_by_email_lookup_hash(lookup_hash)

    assert found is not None
    assert found.id == u.id


@pytest.mark.asyncio
async def test_usuario_repo_get_by_email_lookup_hash_not_found(migrated_session, tenant):
    """GREEN: lookup with non-existent hash returns None."""
    from app.repositories.usuario_repo import UsuarioRepository

    repo = UsuarioRepository(migrated_session, uuid.UUID(int=0))
    found = await repo.get_by_email_lookup_hash("nonexistent" * 5)

    assert found is None


@pytest.mark.asyncio
async def test_usuario_repo_get_by_id_tenant_scoped(migrated_session, tenant):
    """GREEN: get_by_id only returns user in correct tenant."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    from app.repositories.usuario_repo import UsuarioRepository

    email = f"scoped-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Correct tenant — should find
    repo = UsuarioRepository(migrated_session, tenant.id)
    found = await repo.get_by_id(u.id)
    assert found is not None

    # Wrong tenant — should not find
    wrong_tenant = uuid.uuid4()
    repo_wrong = UsuarioRepository(migrated_session, wrong_tenant)
    not_found = await repo_wrong.get_by_id(u.id)
    assert not_found is None


@pytest.mark.asyncio
async def test_usuario_repo_save(migrated_session, tenant, usuario):
    """GREEN: save updates user fields."""
    from app.core.security import hash_password
    from app.repositories.usuario_repo import UsuarioRepository

    repo = UsuarioRepository(migrated_session, tenant.id)

    # Modify and save
    usuario.password_hash = hash_password("NewPass!")
    saved = await repo.save(usuario)

    assert saved is usuario


# ---------------------------------------------------------------------------
# RefreshTokenRepository tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_token_repo_create_and_get(migrated_session, tenant, usuario):
    """GREEN: create a RefreshToken and retrieve it by jti."""
    from app.models.usuario import RefreshToken
    from app.repositories.refresh_token_repo import RefreshTokenRepository

    jti = uuid.uuid4()
    rt = RefreshToken(
        jti=jti,
        user_id=usuario.id,
        tenant_id=tenant.id,
        parent_jti=None,
        family_root_jti=jti,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    repo = RefreshTokenRepository(migrated_session)
    created = await repo.create(rt)
    assert created.jti == jti

    found = await repo.get_by_jti(jti)
    assert found is not None
    assert found.jti == jti
    assert found.revoked_at is None
    assert found.family_root_jti == jti


@pytest.mark.asyncio
async def test_refresh_token_repo_revoke(migrated_session, tenant, usuario):
    """GREEN: revoke sets revoked_at."""
    from app.models.usuario import RefreshToken
    from app.repositories.refresh_token_repo import RefreshTokenRepository

    jti = uuid.uuid4()
    rt = RefreshToken(
        jti=jti,
        user_id=usuario.id,
        tenant_id=tenant.id,
        family_root_jti=jti,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    repo = RefreshTokenRepository(migrated_session)
    await repo.create(rt)

    result = await repo.revoke(jti)
    assert result is True

    revoked = await repo.get_by_jti(jti)
    assert revoked.revoked_at is not None


@pytest.mark.asyncio
async def test_refresh_token_repo_revoke_family(migrated_session, tenant, usuario):
    """GREEN: revoke_family revokes all active tokens with same family_root_jti."""
    from app.models.usuario import RefreshToken
    from app.repositories.refresh_token_repo import RefreshTokenRepository

    family_root = uuid.uuid4()
    repo = RefreshTokenRepository(migrated_session)

    # Create 3 tokens in the same family
    jtis = [uuid.uuid4() for _ in range(3)]
    for jti in jtis:
        rt = RefreshToken(
            jti=jti,
            user_id=usuario.id,
            tenant_id=tenant.id,
            family_root_jti=family_root,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
        await repo.create(rt)

    # Revoke family
    count = await repo.revoke_family(family_root)
    assert count == 3

    # All should be revoked
    for jti in jtis:
        token = await repo.get_by_jti(jti)
        assert token.revoked_at is not None


@pytest.mark.asyncio
async def test_refresh_token_not_found(migrated_session):
    """GREEN: get_by_jti returns None for non-existent jti."""
    from app.repositories.refresh_token_repo import RefreshTokenRepository

    repo = RefreshTokenRepository(migrated_session)
    found = await repo.get_by_jti(uuid.uuid4())
    assert found is None


# ---------------------------------------------------------------------------
# PasswordResetRepository tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_password_reset_repo_create_and_get(migrated_session, tenant, usuario):
    """GREEN: create a PasswordResetToken and retrieve by token_hash."""
    from app.models.usuario import PasswordResetToken
    from app.repositories.password_reset_repo import PasswordResetRepository

    plain = "test-reset-token-12345"
    token_hash = hashlib.sha256(plain.encode()).hexdigest()

    prt = PasswordResetToken(
        user_id=usuario.id,
        tenant_id=tenant.id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    repo = PasswordResetRepository(migrated_session)
    created = await repo.create(prt)
    assert created.token_hash == token_hash
    assert created.used_at is None

    found = await repo.get_by_token_hash(token_hash)
    assert found is not None
    assert found.token_hash == token_hash


@pytest.mark.asyncio
async def test_password_reset_repo_mark_used(migrated_session, tenant, usuario):
    """GREEN: mark_used sets used_at."""
    from app.models.usuario import PasswordResetToken
    from app.repositories.password_reset_repo import PasswordResetRepository

    plain = "another-token"
    token_hash = hashlib.sha256(plain.encode()).hexdigest()

    prt = PasswordResetToken(
        user_id=usuario.id,
        tenant_id=tenant.id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    repo = PasswordResetRepository(migrated_session)
    await repo.create(prt)

    marked = await repo.mark_used(prt)
    assert marked.used_at is not None


@pytest.mark.asyncio
async def test_password_reset_repo_not_found(migrated_session):
    """GREEN: get_by_token_hash returns None for non-existent hash."""
    from app.repositories.password_reset_repo import PasswordResetRepository

    repo = PasswordResetRepository(migrated_session)
    found = await repo.get_by_token_hash("nonexistent" * 4)
    assert found is None
