"""
tests/test_rbac_service.py — TDD tests for RBACService (C-04).

Covers:
  - tiene_permiso: True / False
  - create_rol: éxito y duplicado (409)
  - add_permiso_a_rol: éxito y permiso inexistente (422)
  - tenant isolation en service layer
"""
import uuid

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
        slug=f"svc-{uuid.uuid4().hex[:8]}",
        nombre="Service Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"svc-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def permiso(migrated_session):
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = f"svc:test_{uuid.uuid4().hex[:6]}"
    migrated_session.add(p)
    await migrated_session.flush()
    return p


# ---------------------------------------------------------------------------
# tiene_permiso tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tiene_permiso_true(migrated_session, tenant, usuario, permiso):
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_TIENE")
    await migrated_session.flush()
    await repo.add_permiso(rol.id, permiso.id)
    await repo.asignar_rol(usuario.id, rol.id)
    await migrated_session.flush()

    service = RBACService(migrated_session)
    assert await service.tiene_permiso(usuario.id, tenant.id, permiso.nombre) is True


@pytest.mark.asyncio
async def test_tiene_permiso_false(migrated_session, tenant, usuario, permiso):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    assert await service.tiene_permiso(usuario.id, tenant.id, permiso.nombre) is False


# ---------------------------------------------------------------------------
# create_rol tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_rol_success(migrated_session, tenant):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    rol = await service.create_rol(tenant.id, "ROL_NUEVO", "Descripción")
    assert rol.nombre == "ROL_NUEVO"
    assert rol.tenant_id == tenant.id


@pytest.mark.asyncio
async def test_create_rol_duplicado_raise_409(migrated_session, tenant):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    await service.create_rol(tenant.id, "ROL_DUP")

    with pytest.raises(HTTPException) as exc:
        await service.create_rol(tenant.id, "ROL_DUP")
    assert exc.value.status_code == 409


# ---------------------------------------------------------------------------
# add_permiso_a_rol tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_add_permiso_a_rol_success(migrated_session, tenant, permiso):
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_PERM")
    await migrated_session.flush()

    service = RBACService(migrated_session)
    await service.add_permiso_a_rol(tenant.id, rol.id, permiso.id)

    permisos = await repo.get_permisos(rol.id)
    assert any(p.id == permiso.id for p in permisos)


@pytest.mark.asyncio
async def test_add_permiso_inexistente_raise_422(migrated_session, tenant):
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_422")
    await migrated_session.flush()

    service = RBACService(migrated_session)
    with pytest.raises(HTTPException) as exc:
        await service.add_permiso_a_rol(tenant.id, rol.id, uuid.uuid4())
    assert exc.value.status_code == 422


# ---------------------------------------------------------------------------
# delete_rol tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_rol_not_found_404(migrated_session, tenant):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    with pytest.raises(HTTPException) as exc:
        await service.delete_rol(tenant.id, uuid.uuid4())
    assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# add_permiso_a_rol edge cases
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_add_permiso_rol_not_found_404(migrated_session, tenant, permiso):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    with pytest.raises(HTTPException) as exc:
        await service.add_permiso_a_rol(tenant.id, uuid.uuid4(), permiso.id)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_add_permiso_idempotente(migrated_session, tenant, permiso):
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_IDEMPOTENTE")
    await migrated_session.flush()

    service = RBACService(migrated_session)
    await service.add_permiso_a_rol(tenant.id, rol.id, permiso.id)
    # Segunda llamada — idempotente, no lanza excepción
    await service.add_permiso_a_rol(tenant.id, rol.id, permiso.id)


# ---------------------------------------------------------------------------
# remove_permiso_de_rol error paths
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_remove_permiso_rol_not_found_404(migrated_session, tenant):
    from app.services.rbac_service import RBACService

    service = RBACService(migrated_session)
    with pytest.raises(HTTPException) as exc:
        await service.remove_permiso_de_rol(tenant.id, uuid.uuid4(), uuid.uuid4())
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_remove_permiso_no_asignado_404(migrated_session, tenant, permiso):
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_UNASSIGNED")
    await migrated_session.flush()

    service = RBACService(migrated_session)
    with pytest.raises(HTTPException) as exc:
        await service.remove_permiso_de_rol(tenant.id, rol.id, permiso.id)
    assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# tenant isolation test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tenant_isolation_roles(migrated_session, tenant):
    from app.models.tenant import Tenant, TenantEstado
    from app.services.rbac_service import RBACService

    tenant_b = Tenant(
        slug=f"iso-b-{uuid.uuid4().hex[:8]}",
        nombre="Tenant B",
        estado=TenantEstado.activo,
    )
    migrated_session.add(tenant_b)
    await migrated_session.flush()

    service = RBACService(migrated_session)
    await service.create_rol(tenant.id, "ROL_ISO_A")
    await service.create_rol(tenant_b.id, "ROL_ISO_B")

    roles_a = await service.list_roles(tenant.id)
    roles_b = await service.list_roles(tenant_b.id)

    nombres_a = {r.nombre for r in roles_a}
    nombres_b = {r.nombre for r in roles_b}

    assert "ROL_ISO_A" in nombres_a
    assert "ROL_ISO_B" not in nombres_a
    assert "ROL_ISO_B" in nombres_b
    assert "ROL_ISO_A" not in nombres_b
