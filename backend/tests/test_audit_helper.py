"""
tests/test_audit_helper.py — TDD tests for the audit() helper function (C-05).

Tests (Strict TDD — RED → GREEN → TRIANGULATE → REFACTOR):
  test_audit_helper_registra_campos_completos
    audit() inserts a row with all fields correctly populated.

  test_audit_helper_registra_con_impersonado
    audit() with impersonado_id stores it in the row.

  test_audit_helper_sin_commit_no_persiste
    audit() without subsequent commit → rollback → row not found in a new query.

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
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
        slug=f"helper-test-{uuid.uuid4().hex[:8]}",
        nombre="Helper Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"helper-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("HelperPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# RED → GREEN: audit() with all fields
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_helper_registra_campos_completos(migrated_session, usuario, tenant):
    """GREEN: audit() inserts a row with all fields correctly populated.

    Verifies: PADRON_CARGAR scenario from the spec.
    """
    from app.core.audit import audit
    from app.models.audit_log import AuditLog

    accion = "PADRON_CARGAR"
    detalle = {"archivo": "padron_2026.csv"}
    filas_afectadas = 150
    ip = "10.0.0.1"
    user_agent = "Mozilla/5.0"

    await audit(
        migrated_session,
        actor_id=usuario.id,
        tenant_id=tenant.id,
        accion=accion,
        detalle=detalle,
        filas_afectadas=filas_afectadas,
        ip=ip,
        user_agent=user_agent,
    )
    await migrated_session.commit()

    stmt = select(AuditLog).where(
        AuditLog.actor_id == usuario.id,
        AuditLog.accion == accion,
    )
    result = await migrated_session.execute(stmt)
    row = result.scalar_one_or_none()

    assert row is not None, "audit() must insert a row"
    assert row.actor_id == usuario.id
    assert row.tenant_id == tenant.id
    assert row.accion == accion
    assert row.detalle == detalle
    assert row.filas_afectadas == filas_afectadas
    assert row.ip == ip
    assert row.user_agent == user_agent
    assert row.impersonado_id is None  # not set in this call
    assert row.fecha_hora is not None  # server-generated timestamp


# ---------------------------------------------------------------------------
# TRIANGULATE: audit() with impersonado_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_helper_registra_con_impersonado(migrated_session, usuario, tenant):
    """TRIANGULATE: audit() with impersonado_id stores it on the row."""
    from app.core.audit import audit
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.audit_log import AuditLog
    from app.models.usuario import Usuario

    # Second user as impersonation target
    email2 = f"target-helper-{uuid.uuid4().hex[:8]}@example.com"
    target = Usuario(
        email=email2,
        email_lookup_hash=compute_email_lookup_hash(email2),
        password_hash=hash_password("TargetPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(target)
    await migrated_session.flush()

    await audit(
        migrated_session,
        actor_id=usuario.id,
        tenant_id=tenant.id,
        accion="IMPERSONACION_INICIAR",
        detalle={"impersonado_id": str(target.id)},
        impersonado_id=target.id,
    )
    await migrated_session.commit()

    stmt = select(AuditLog).where(
        AuditLog.actor_id == usuario.id,
        AuditLog.accion == "IMPERSONACION_INICIAR",
    )
    result = await migrated_session.execute(stmt)
    row = result.scalar_one_or_none()

    assert row is not None
    assert row.impersonado_id == target.id
    assert row.actor_id == usuario.id  # actor is NEVER the impersonated user


# ---------------------------------------------------------------------------
# TRIANGULATE: no commit → row does not persist
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_helper_sin_commit_no_persiste(test_engine):
    """TRIANGULATE: audit() without commit + rollback → row not in DB.

    This test uses independent sessions to verify transaction isolation:
    1. Session SETUP: create tenant and user and COMMIT them (so they persist).
    2. Session A: calls audit() but rolls back (no commit).
    3. Session B: queries the DB — the row must NOT exist.
    4. Session CLEANUP: remove tenant and user.
    """
    from app.core.audit import audit
    from app.core.database import Base
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.audit_log import AuditLog
    from app.models.tenant import Tenant, TenantEstado
    from app.models.usuario import Usuario
    import app.models  # noqa: F401

    # Ensure tables exist (other tests may have dropped them)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )

    # Session SETUP: create persistent tenant + user
    async with factory() as setup_session:
        t = Tenant(
            slug=f"no-commit-{uuid.uuid4().hex[:8]}",
            nombre="No Commit Test",
            estado=TenantEstado.activo,
        )
        setup_session.add(t)
        await setup_session.flush()

        email = f"no-commit-{uuid.uuid4().hex[:8]}@example.com"
        u = Usuario(
            email=email,
            email_lookup_hash=compute_email_lookup_hash(email),
            password_hash=hash_password("NoCommit123!"),
            tenant_id=t.id,
        )
        setup_session.add(u)
        await setup_session.flush()
        await setup_session.commit()

        tenant_id = t.id
        actor_id = u.id

    unique_accion = f"NO_COMMIT_{uuid.uuid4().hex[:8]}"

    # Session A: call audit() then rollback (no commit)
    async with factory() as session_a:
        await audit(
            session_a,
            actor_id=actor_id,
            tenant_id=tenant_id,
            accion=unique_accion,
        )
        # Flush (so the row is visible within session_a) but do NOT commit
        await session_a.flush()
        # Rollback — undoes the flush
        await session_a.rollback()

    # Session B: check that the row is NOT in the DB
    async with factory() as session_b:
        stmt = select(AuditLog).where(AuditLog.accion == unique_accion)
        result = await session_b.execute(stmt)
        row = result.scalar_one_or_none()

    assert row is None, (
        f"audit() without commit should NOT persist the row. "
        f"Found a row with accion='{unique_accion}' after rollback."
    )


# ---------------------------------------------------------------------------
# Bonus: audit() minimal call (only required fields)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_helper_solo_campos_obligatorios(migrated_session, usuario, tenant):
    """TRIANGULATE: audit() with only required fields (no optional args) works."""
    from app.core.audit import audit
    from app.models.audit_log import AuditLog

    accion = "MINIMAL_ACTION"

    await audit(
        migrated_session,
        actor_id=usuario.id,
        tenant_id=tenant.id,
        accion=accion,
    )
    await migrated_session.commit()

    stmt = select(AuditLog).where(
        AuditLog.actor_id == usuario.id,
        AuditLog.accion == accion,
    )
    result = await migrated_session.execute(stmt)
    row = result.scalar_one_or_none()

    assert row is not None
    assert row.filas_afectadas == 0  # default
    assert row.detalle is None  # default
    assert row.impersonado_id is None  # default
    assert row.ip is None  # default
    assert row.user_agent is None  # default
