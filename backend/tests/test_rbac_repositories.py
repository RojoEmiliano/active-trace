"""
tests/test_rbac_repositories.py — TDD tests for RBAC repositories (C-04).

Covers:
  - PermisoRepository: get_all, get_by_id, get_by_nombre
  - RolRepository: get_all, get_by_id, get_by_nombre, create, soft_delete
  - RolRepository: add_permiso, remove_permiso, get_permisos
  - RolRepository: get_permisos_efectivos — union, tenant isolation, vigencia

All tests use real PostgreSQL (no mocks). Requires DATABASE_URL_TEST to be set.
"""
import uuid
from datetime import UTC, datetime

import pytest
import pytest_asyncio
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
        slug=f"rbac-repo-{uuid.uuid4().hex[:8]}",
        nombre="RBAC Repo Test",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def tenant_b(migrated_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"rbac-b-{uuid.uuid4().hex[:8]}",
        nombre="RBAC Tenant B",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"rbac-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TestPass!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def permiso(migrated_session):
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = f"test:permiso_{uuid.uuid4().hex[:6]}"
    p.descripcion = "Permiso de test"
    migrated_session.add(p)
    await migrated_session.flush()
    return p


@pytest_asyncio.fixture
async def rol(migrated_session, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    r = await repo.create("TEST_ROL", "Rol de test")
    await migrated_session.flush()
    return r


# ---------------------------------------------------------------------------
# PermisoRepository tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_permiso_repo_get_all_returns_permisos(migrated_session, permiso):
    from app.repositories.permiso_repo import PermisoRepository

    repo = PermisoRepository(migrated_session)
    result = await repo.get_all()
    assert any(p.id == permiso.id for p in result)


@pytest.mark.asyncio
async def test_permiso_repo_get_by_id_found(migrated_session, permiso):
    from app.repositories.permiso_repo import PermisoRepository

    repo = PermisoRepository(migrated_session)
    found = await repo.get_by_id(permiso.id)
    assert found is not None
    assert found.id == permiso.id


@pytest.mark.asyncio
async def test_permiso_repo_get_by_id_not_found(migrated_session):
    from app.repositories.permiso_repo import PermisoRepository

    repo = PermisoRepository(migrated_session)
    found = await repo.get_by_id(uuid.uuid4())
    assert found is None


@pytest.mark.asyncio
async def test_permiso_repo_get_by_nombre_found(migrated_session, permiso):
    from app.repositories.permiso_repo import PermisoRepository

    repo = PermisoRepository(migrated_session)
    found = await repo.get_by_nombre(permiso.nombre)
    assert found is not None
    assert found.nombre == permiso.nombre


@pytest.mark.asyncio
async def test_permiso_repo_get_by_nombre_not_found(migrated_session):
    from app.repositories.permiso_repo import PermisoRepository

    repo = PermisoRepository(migrated_session)
    found = await repo.get_by_nombre("inexistente:permiso")
    assert found is None


# ---------------------------------------------------------------------------
# RolRepository — CRUD tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rol_repo_get_all_scoped_to_tenant(migrated_session, tenant, tenant_b):
    from app.repositories.rol_repo import RolRepository

    repo_a = RolRepository(migrated_session, tenant.id)
    repo_b = RolRepository(migrated_session, tenant_b.id)

    await repo_a.create("ROL_A")
    await repo_b.create("ROL_B")
    await migrated_session.flush()

    roles_a = await repo_a.get_all()
    roles_b = await repo_b.get_all()

    nombres_a = {r.nombre for r in roles_a}
    nombres_b = {r.nombre for r in roles_b}

    assert "ROL_A" in nombres_a
    assert "ROL_B" not in nombres_a
    assert "ROL_B" in nombres_b
    assert "ROL_A" not in nombres_b


@pytest.mark.asyncio
async def test_rol_repo_get_by_nombre_not_found(migrated_session, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    found = await repo.get_by_nombre("ROL_INEXISTENTE")
    assert found is None


@pytest.mark.asyncio
async def test_rol_repo_soft_delete(migrated_session, tenant, rol):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    result = await repo.soft_delete(rol.id)
    assert result is True

    # Soft-deleted rol not found
    found = await repo.get_by_id(rol.id)
    assert found is None


@pytest.mark.asyncio
async def test_rol_repo_soft_delete_not_found(migrated_session, tenant):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    result = await repo.soft_delete(uuid.uuid4())
    assert result is False


# ---------------------------------------------------------------------------
# RolRepository — RolPermiso tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rol_repo_add_and_get_permisos(migrated_session, tenant, rol, permiso):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    permisos = await repo.get_permisos(rol.id)
    assert any(p.id == permiso.id for p in permisos)


@pytest.mark.asyncio
async def test_rol_repo_remove_permiso(migrated_session, tenant, rol, permiso):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    await repo.add_permiso(rol.id, permiso.id)
    await migrated_session.flush()

    removed = await repo.remove_permiso(rol.id, permiso.id)
    assert removed is True

    permisos = await repo.get_permisos(rol.id)
    assert not any(p.id == permiso.id for p in permisos)


@pytest.mark.asyncio
async def test_rol_repo_remove_permiso_not_assigned(migrated_session, tenant, rol, permiso):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    removed = await repo.remove_permiso(rol.id, permiso.id)
    assert removed is False


# ---------------------------------------------------------------------------
# RolRepository — desasignar_rol tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_desasignar_rol(migrated_session, tenant, usuario):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    rol = await repo.create("ROL_DESASIGNAR")
    await migrated_session.flush()
    await repo.asignar_rol(usuario.id, rol.id)
    await migrated_session.flush()

    removed = await repo.desasignar_rol(usuario.id, rol.id)
    assert removed is True

    removed2 = await repo.desasignar_rol(usuario.id, rol.id)
    assert removed2 is False


# ---------------------------------------------------------------------------
# RolRepository — get_permisos_efectivos tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_permisos_efectivos_sin_roles(migrated_session, tenant, usuario):
    from app.repositories.rol_repo import RolRepository

    repo = RolRepository(migrated_session, tenant.id)
    efectivos = await repo.get_permisos_efectivos(usuario.id)
    assert efectivos == set()


@pytest.mark.asyncio
async def test_get_permisos_efectivos_union_de_roles(
    migrated_session, tenant, usuario, permiso
):
    from app.models.permiso import Permiso
    from app.repositories.rol_repo import RolRepository

    # Segundo permiso
    p2 = Permiso()
    p2.nombre = f"test:p2_{uuid.uuid4().hex[:6]}"
    migrated_session.add(p2)
    await migrated_session.flush()

    repo = RolRepository(migrated_session, tenant.id)

    # Rol 1 con permiso 1
    rol1 = await repo.create("ROL_UNION_1")
    await migrated_session.flush()
    await repo.add_permiso(rol1.id, permiso.id)

    # Rol 2 con permiso 2
    rol2 = await repo.create("ROL_UNION_2")
    await migrated_session.flush()
    await repo.add_permiso(rol2.id, p2.id)

    # Asignar ambos roles al usuario
    await repo.asignar_rol(usuario.id, rol1.id)
    await repo.asignar_rol(usuario.id, rol2.id)
    await migrated_session.flush()

    efectivos = await repo.get_permisos_efectivos(usuario.id)
    assert permiso.nombre in efectivos
    assert p2.nombre in efectivos


@pytest.mark.asyncio
async def test_get_permisos_efectivos_tenant_isolation(
    migrated_session, tenant, tenant_b, usuario, permiso
):
    """Permisos de tenant A no son visibles en tenant B."""
    from app.repositories.rol_repo import RolRepository

    repo_a = RolRepository(migrated_session, tenant.id)
    rol_a = await repo_a.create("ROL_ISOLATION")
    await migrated_session.flush()
    await repo_a.add_permiso(rol_a.id, permiso.id)
    await repo_a.asignar_rol(usuario.id, rol_a.id)
    await migrated_session.flush()

    # Desde perspectiva de tenant B, el usuario no tiene permisos
    repo_b = RolRepository(migrated_session, tenant_b.id)
    efectivos_b = await repo_b.get_permisos_efectivos(usuario.id)
    assert permiso.nombre not in efectivos_b
