"""
tests/test_usuario_model.py — TDD tests for Usuario, RefreshToken, PasswordResetToken models (C-03).

Tests use a real PostgreSQL database (no mocks). Requires DATABASE_URL_TEST to be set.

C-32: fix-email-uniqueness-per-tenant
  - test_mismo_email_en_tenants_distintos_debe_ser_permitido: RED before constraint fix, GREEN after.
  - test_mismo_email_en_mismo_tenant_debe_fallar: Triangulation — intra-tenant uniqueness still enforced.
"""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def migrated_session(test_engine):
    """Session against a DB that has had the 002 migration applied.

    Creates all tables before the session (handles scenarios where test_tenant_model.py
    may have dropped them during its teardown) and drops them after to leave DB clean.
    """
    from app.core.database import Base
    import app.models  # noqa: F401 — ensure all models are registered on Base.metadata

    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    # Ensure all tables exist (idempotent if already present)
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

    # Drop all tables after the test to leave a clean state
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def tenant(migrated_session):
    """Create a Tenant for FK references."""
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"test-{uuid.uuid4().hex[:8]}",
        nombre="Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def tenant_b(migrated_session):
    """Create a second Tenant for isolation tests."""
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"test-b-{uuid.uuid4().hex[:8]}",
        nombre="Test Tenant B",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


# ---------------------------------------------------------------------------
# Usuario model tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_usuario_persists_with_uuid_and_defaults(migrated_session, tenant):
    """GREEN: persisting a Usuario yields UUID id, null totp_secret, null deleted_at, timestamps."""
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    hashed = hash_password("TestPass123!")
    email = "test@example.com"
    lookup_hash = compute_email_lookup_hash(email)

    u = Usuario(
        email=email,
        email_lookup_hash=lookup_hash,
        password_hash=hashed,
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    assert u.id is not None
    assert isinstance(u.id, uuid.UUID)
    assert u.totp_secret is None
    assert u.deleted_at is None
    assert u.created_at is not None
    assert u.updated_at is not None


@pytest.mark.asyncio
async def test_email_stored_as_ciphertext(migrated_session, tenant):
    """TRIANGULATE: email column stores ciphertext, not plaintext."""
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    email = "plaincheck@example.com"
    lookup_hash = compute_email_lookup_hash(email)
    u = Usuario(
        email=email,
        email_lookup_hash=lookup_hash,
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    # Inspect the raw DB value
    result = await migrated_session.execute(
        text("SELECT email FROM usuarios WHERE id = :id"),
        {"id": str(u.id)},
    )
    raw_email = result.scalar_one()
    assert email not in raw_email  # ciphertext, not plaintext


@pytest.mark.asyncio
async def test_tenant_isolation(migrated_session, tenant, tenant_b):
    """TRIANGULATE: querying tenant A never returns tenant B users."""
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario
    from sqlalchemy import select

    email_a = "usera@example.com"
    email_b = "userb@example.com"

    u_a = Usuario(
        email=email_a,
        email_lookup_hash=compute_email_lookup_hash(email_a),
        password_hash=hash_password("PassA!"),
        tenant_id=tenant.id,
    )
    u_b = Usuario(
        email=email_b,
        email_lookup_hash=compute_email_lookup_hash(email_b),
        password_hash=hash_password("PassB!"),
        tenant_id=tenant_b.id,
    )
    migrated_session.add(u_a)
    migrated_session.add(u_b)
    await migrated_session.flush()

    result = await migrated_session.execute(
        select(Usuario).where(
            Usuario.tenant_id == tenant.id,
            Usuario.deleted_at.is_(None),
        )
    )
    users_in_a = result.scalars().all()
    ids_in_a = [u.id for u in users_in_a]
    assert u_a.id in ids_in_a
    assert u_b.id not in ids_in_a


# ---------------------------------------------------------------------------
# RefreshToken model tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_token_active_on_create(migrated_session, tenant):
    """TRIANGULATE: new refresh has revoked_at=null, family_root_jti=jti."""
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario, RefreshToken

    email = "refresh@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    jti = uuid.uuid4()
    rt = RefreshToken(
        jti=jti,
        user_id=u.id,
        tenant_id=tenant.id,
        parent_jti=None,
        family_root_jti=jti,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    migrated_session.add(rt)
    await migrated_session.flush()

    assert rt.revoked_at is None
    assert rt.family_root_jti == jti


# ---------------------------------------------------------------------------
# PasswordResetToken model tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_password_reset_token_stores_hash_not_plain(migrated_session, tenant):
    """TRIANGULATE: password_reset_token stores only SHA-256 hash, not plaintext."""
    import hashlib
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario, PasswordResetToken

    email = "reset@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()

    plain_token = "some-random-reset-token-value"
    token_hash = hashlib.sha256(plain_token.encode()).hexdigest()

    prt = PasswordResetToken(
        user_id=u.id,
        tenant_id=tenant.id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    migrated_session.add(prt)
    await migrated_session.flush()

    # Verify we only stored the hash
    result = await migrated_session.execute(
        text("SELECT token_hash FROM password_reset_tokens WHERE id = :id"),
        {"id": str(prt.id)},
    )
    stored = result.scalar_one()
    assert stored == token_hash
    assert plain_token not in stored
    assert prt.used_at is None


# ---------------------------------------------------------------------------
# C-32: fix-email-uniqueness-per-tenant
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mismo_email_en_tenants_distintos_debe_ser_permitido(
    migrated_session,
    tenant,
    tenant_b,
):
    """RED (before fix): mismo email en tenants distintos falla con IntegrityError.
    GREEN (after fix): constraint compuesto (tenant_id, email_lookup_hash) permite
    el mismo email en tenants diferentes — multi-tenancy correcto.

    C-32: fix-email-uniqueness-per-tenant
    """
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    email = "docente@utnsf.edu.ar"
    hash_email = compute_email_lookup_hash(email)

    usuario_a = Usuario(
        tenant_id=tenant.id,
        email_lookup_hash=hash_email,
        email=email,
        password_hash=hash_password("pass"),
    )
    migrated_session.add(usuario_a)
    await migrated_session.flush()

    usuario_b = Usuario(
        tenant_id=tenant_b.id,
        email_lookup_hash=hash_email,
        email=email,
        password_hash=hash_password("pass"),
    )
    migrated_session.add(usuario_b)
    # After C-32 fix: must NOT raise IntegrityError (same email, different tenant)
    await migrated_session.flush()

    assert usuario_a.id is not None
    assert usuario_b.id is not None
    assert usuario_a.id != usuario_b.id
    assert usuario_a.tenant_id != usuario_b.tenant_id


@pytest.mark.asyncio
async def test_mismo_email_en_mismo_tenant_debe_fallar(
    migrated_session,
    tenant,
):
    """TRIANGULATE: mismo email en el mismo tenant DEBE violar el constraint.

    El constraint compuesto (tenant_id, email_lookup_hash) sigue aplicando
    unicidad dentro del mismo tenant — el comportamiento intra-tenant no cambia.

    C-32: fix-email-uniqueness-per-tenant
    """
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    email = "docente@utnsf.edu.ar"
    hash_email = compute_email_lookup_hash(email)

    usuario_1 = Usuario(
        tenant_id=tenant.id,
        email_lookup_hash=hash_email,
        email=email,
        password_hash=hash_password("pass1"),
    )
    migrated_session.add(usuario_1)
    await migrated_session.flush()

    usuario_2 = Usuario(
        tenant_id=tenant.id,
        email_lookup_hash=hash_email,
        email=email,
        password_hash=hash_password("pass2"),
    )
    migrated_session.add(usuario_2)
    # Same email in same tenant MUST raise IntegrityError
    with pytest.raises(IntegrityError):
        await migrated_session.flush()
