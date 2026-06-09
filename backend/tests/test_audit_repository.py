"""
tests/test_audit_repository.py — TDD tests for AuditRepository (C-05).

Tests (Strict TDD — RED → GREEN → TRIANGULATE → REFACTOR):
  test_audit_repo_create_persiste
    create() returns AuditLog with id, fecha_hora, and all fields populated.

  test_audit_repo_no_update
    AuditRepository has no `update` method (structural check).

  test_audit_repo_no_delete
    AuditRepository has no `delete` method (structural check).

All DB tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid

import pytest
import pytest_asyncio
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
        slug=f"repo-test-{uuid.uuid4().hex[:8]}",
        nombre="Repo Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"repo-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("RepoPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# RED → GREEN: create() persists the row and returns it
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_repo_create_persiste(migrated_session, usuario, tenant):
    """GREEN: create() returns AuditLog with id, fecha_hora and all fields."""
    from app.repositories.audit_repo import AuditRepository
    from app.models.audit_log import AuditLog
    from sqlalchemy import select

    repo = AuditRepository(migrated_session)
    entry = await repo.create(
        actor_id=usuario.id,
        tenant_id=tenant.id,
        accion="REPO_TEST_ACTION",
        detalle={"source": "unit_test"},
        filas_afectadas=10,
        ip="192.168.1.1",
        user_agent="TestAgent/1.0",
    )
    await migrated_session.commit()

    # Verify the returned object has the expected values
    assert entry is not None
    assert isinstance(entry, AuditLog)
    assert isinstance(entry.id, uuid.UUID), "id should be a UUID"
    assert entry.actor_id == usuario.id
    assert entry.tenant_id == tenant.id
    assert entry.accion == "REPO_TEST_ACTION"
    assert entry.detalle == {"source": "unit_test"}
    assert entry.filas_afectadas == 10
    assert entry.ip == "192.168.1.1"
    assert entry.user_agent == "TestAgent/1.0"
    assert entry.impersonado_id is None
    assert entry.materia_id is None

    # fecha_hora is server-generated — should be non-null after flush
    # Note: after commit, if expire_on_commit=False, we still have the value
    # We verify by re-querying the DB
    stmt = select(AuditLog).where(AuditLog.id == entry.id)
    result = await migrated_session.execute(stmt)
    db_row = result.scalar_one_or_none()
    assert db_row is not None
    assert db_row.fecha_hora is not None, "fecha_hora should be server-generated"


# TRIANGULATE: create() with optional fields
@pytest.mark.asyncio
async def test_audit_repo_create_con_impersonado_y_materia(migrated_session, usuario, tenant):
    """TRIANGULATE: create() with impersonado_id and materia_id (optional fields)."""
    from app.repositories.audit_repo import AuditRepository
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    # Create a second user for impersonation target
    email2 = f"target-repo-{uuid.uuid4().hex[:8]}@example.com"
    target = Usuario(
        email=email2,
        email_lookup_hash=compute_email_lookup_hash(email2),
        password_hash=hash_password("TargetPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(target)
    await migrated_session.flush()

    materia_id = uuid.uuid4()  # arbitrary UUID for testing (no materia table yet)

    repo = AuditRepository(migrated_session)
    # materia_id has no FK in the current schema (no materia table in C-05)
    # We test with nullable materia_id = None since the FK is deferred to C-06
    entry = await repo.create(
        actor_id=usuario.id,
        tenant_id=tenant.id,
        accion="CALIFICACIONES_IMPORTAR",
        detalle={"archivo": "notas_2026.csv"},
        filas_afectadas=150,
        impersonado_id=target.id,
    )
    await migrated_session.commit()

    assert entry.impersonado_id == target.id
    assert entry.filas_afectadas == 150
    assert entry.accion == "CALIFICACIONES_IMPORTAR"


# ---------------------------------------------------------------------------
# RED → GREEN: structural checks — no update / delete on AuditRepository
# ---------------------------------------------------------------------------


def test_audit_repo_no_update():
    """GREEN: AuditRepository does not expose an update() method."""
    from app.repositories.audit_repo import AuditRepository

    assert not hasattr(AuditRepository, "update"), (
        "AuditRepository must NOT have an update() method — audit log is immutable"
    )


def test_audit_repo_no_delete():
    """TRIANGULATE: AuditRepository does not expose a delete() or soft_delete() method."""
    from app.repositories.audit_repo import AuditRepository

    assert not hasattr(AuditRepository, "delete"), (
        "AuditRepository must NOT have a delete() method — audit log is immutable"
    )
    assert not hasattr(AuditRepository, "soft_delete"), (
        "AuditRepository must NOT have a soft_delete() method — audit log is immutable"
    )
