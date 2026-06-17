"""
tests/test_rol_repo_soft_delete.py — TDD tests for Fix 2: soft delete in RolPermiso and UsuarioRol.

Covers:
  2.3 RED: revocar_permiso() does NOT hard-delete — record remains with deleted_at IS NOT NULL
  2.5 RED: desasignar_rol() does NOT hard-delete — record remains with deleted_at IS NOT NULL
  2.8 TRIANGULATE: has_permiso() returns False after revocar_permiso()
                   has_permiso() returns True when deleted_at IS NULL (active record)

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select, text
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
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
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
        slug=f"soft-del-{uuid.uuid4().hex[:8]}",
        nombre="Soft Delete Test",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"sd-{uuid.uuid4().hex[:8]}@test.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P@ss!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def permiso(migrated_session):
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = f"test:perm_{uuid.uuid4().hex[:6]}"
    p.descripcion = "Test permiso"
    migrated_session.add(p)
    await migrated_session.flush()
    return p


@pytest_asyncio.fixture
async def rol(migrated_session, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    r = await repo.create(f"ROL_SD_{uuid.uuid4().hex[:6]}", "Test rol soft delete")
    await migrated_session.flush()
    return r


# ---------------------------------------------------------------------------
# 2.3 RED → GREEN: revocar_permiso does NOT hard-delete
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_revocar_permiso_nao_hard_delete_registro_permanece(
    migrated_session, tenant, rol, permiso
):
    """
    2.3 RED: revocar_permiso() does NOT issue hard DELETE.
    After revocation, the row must still exist in DB with deleted_at IS NOT NULL.

    AFTER fix: remove_permiso sets rp.deleted_at = utcnow(), record stays in DB.
    """
    from app.models.rol import RolPermiso
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    # Assign permission first
    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # Revoke (soft delete)
    removed = await repo.remove_permiso(rol.id, permiso.id)
    assert removed is True, "remove_permiso should return True when record found"
    await migrated_session.flush()

    # Verify: the row STILL EXISTS in the DB (not hard-deleted)
    stmt = select(RolPermiso).where(
        RolPermiso.rol_id == rol.id,
        RolPermiso.permiso_id == permiso.id,
    )
    result = await migrated_session.execute(stmt)
    rp = result.scalar_one_or_none()

    assert rp is not None, (
        "RolPermiso record must remain in DB after revocar_permiso (soft delete, not hard delete)"
    )
    assert rp.deleted_at is not None, (
        "deleted_at must be set (non-NULL) after revocar_permiso — indicates soft delete was applied"
    )


# ---------------------------------------------------------------------------
# 2.5 RED → GREEN: desasignar_rol does NOT hard-delete
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_desasignar_rol_nao_hard_delete_registro_permanece(
    migrated_session, tenant, usuario, rol
):
    """
    2.5 RED: desasignar_rol() does NOT issue hard DELETE.
    After unassignment, the row must still exist in DB with deleted_at IS NOT NULL.

    AFTER fix: desasignar_rol sets ur.deleted_at = utcnow(), record stays in DB.
    """
    from app.models.usuario_rol import UsuarioRol
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    # Assign role first
    await repo.asignar_rol(usuario.id, rol.id)
    await migrated_session.flush()

    # Unassign (soft delete)
    removed = await repo.desasignar_rol(usuario.id, rol.id)
    assert removed is True, "desasignar_rol should return True when record found"
    await migrated_session.flush()

    # Verify: the row STILL EXISTS in the DB (not hard-deleted)
    stmt = select(UsuarioRol).where(
        UsuarioRol.usuario_id == usuario.id,
        UsuarioRol.rol_id == rol.id,
    )
    result = await migrated_session.execute(stmt)
    ur = result.scalar_one_or_none()

    assert ur is not None, (
        "UsuarioRol record must remain in DB after desasignar_rol (soft delete, not hard delete)"
    )
    assert ur.deleted_at is not None, (
        "deleted_at must be set (non-NULL) after desasignar_rol — indicates soft delete was applied"
    )


# ---------------------------------------------------------------------------
# 2.8 TRIANGULATE: has_permiso returns False after revocation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_has_permiso_falso_despues_de_revocar(migrated_session, tenant, rol, permiso):
    """
    2.8 TRIANGULATE: has_permiso() returns False after revocar_permiso().
    The soft-deleted row (deleted_at IS NOT NULL) must not be counted as active.
    """
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # Verify it's there before revocation
    has_before = await repo.has_permiso(rol.id, permiso.id)
    assert has_before is True, "has_permiso should be True before revocation"

    # Revoke
    await repo.remove_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # has_permiso must return False for soft-deleted record
    has_after = await repo.has_permiso(rol.id, permiso.id)
    assert has_after is False, (
        "has_permiso must return False after revocar_permiso (deleted_at IS NOT NULL records ignored)"
    )


@pytest.mark.asyncio
async def test_has_permiso_verdadero_cuando_deleted_at_es_null(
    migrated_session, tenant, rol, permiso
):
    """
    2.8 TRIANGULATE: has_permiso() returns True when the record has deleted_at = NULL (active).
    Confirms that the deleted_at IS NULL filter does not exclude active records.
    """
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # Active record (deleted_at = NULL) should be recognized
    has = await repo.has_permiso(rol.id, permiso.id)
    assert has is True, "has_permiso must return True for an active record (deleted_at IS NULL)"


@pytest.mark.asyncio
async def test_get_permisos_no_incluye_soft_deleted(migrated_session, tenant, rol, permiso):
    """
    2.8 TRIANGULATE: get_permisos() does not include soft-deleted RolPermiso entries.
    """
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # Verify present before
    permisos_before = await repo.get_permisos(rol.id)
    assert any(p.id == permiso.id for p in permisos_before)

    # Revoke (soft delete)
    await repo.remove_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    # Verify absent after (soft-deleted row excluded)
    permisos_after = await repo.get_permisos(rol.id)
    assert not any(p.id == permiso.id for p in permisos_after), (
        "get_permisos must not include permisos with deleted_at IS NOT NULL"
    )


@pytest.mark.asyncio
async def test_desasignar_rol_segunda_vez_retorna_false(migrated_session, tenant, usuario, rol):
    """
    2.8 TRIANGULATE: calling desasignar_rol() a second time returns False
    (soft-deleted record not found as active).
    """
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)

    await repo.asignar_rol(usuario.id, rol.id)
    await migrated_session.flush()

    removed_first = await repo.desasignar_rol(usuario.id, rol.id)
    assert removed_first is True

    await migrated_session.flush()

    removed_second = await repo.desasignar_rol(usuario.id, rol.id)
    assert removed_second is False, (
        "desasignar_rol must return False when the record is already soft-deleted"
    )
