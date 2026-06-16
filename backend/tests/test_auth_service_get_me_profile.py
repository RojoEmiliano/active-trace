"""
tests/test_auth_service_get_me_profile.py — TDD unit tests for
auth_service.get_me_profile (C-36 refactor-auth-me-service).

RED: fails until get_me_profile is implemented in auth_service.py
     with AttributeError: module 'app.services.auth_service' has no attribute 'get_me_profile'
GREEN: function exists and returns a MeResponse with the correct fields.
TRIANGULATE:
  - Case 1: user with no roles assigned → roles==[], permissions==[]
  - Case 2: user with a role + permission → roles and permissions populated

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Table creation fixture
# ---------------------------------------------------------------------------


async def _drop_all_clean(conn) -> None:
    """drop_all + drop leftover PostgreSQL ENUM types that SQLAlchemy misses."""
    from app.core.database import Base
    import app.models  # noqa: F401
    from sqlalchemy import text

    await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
    result = await conn.execute(
        text(
            "SELECT typname FROM pg_type "
            "WHERE typcategory = 'E' "
            "AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')"
        )
    )
    for (typname,) in result.fetchall():
        await conn.execute(text(f'DROP TYPE IF EXISTS "{typname}" CASCADE'))


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    """Create all tables before each test. Drop tables + ENUMs after."""
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _make_session_factory(test_engine):
    return async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )


async def _create_tenant(session: AsyncSession):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"svc-test-{uuid.uuid4().hex[:8]}",
        nombre="Service Test Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def _create_user(session: AsyncSession, tenant_id: uuid.UUID):
    from app.models.usuario import Usuario, UsuarioEstado
    from app.core.security import hash_password, compute_email_lookup_hash

    email = f"svc-{uuid.uuid4().hex[:8]}@test.com"
    u = Usuario()
    u.tenant_id = tenant_id
    u.email = email
    u.email_lookup_hash = compute_email_lookup_hash(email)
    u.password_hash = hash_password("password123!")
    u.nombre = "Service User"
    u.estado = UsuarioEstado.activo
    session.add(u)
    await session.flush()
    return u, email


# ---------------------------------------------------------------------------
# Tests — RED → GREEN → TRIANGULATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_me_profile_exists_in_auth_service():
    """RED guard: verify get_me_profile is importable from auth_service.

    Before implementation this fails with:
        AttributeError: module 'app.services.auth_service' has no attribute 'get_me_profile'
    After GREEN it imports cleanly.
    """
    from app.services import auth_service

    assert hasattr(auth_service, "get_me_profile"), (
        "get_me_profile not found in auth_service — implement it!"
    )


@pytest.mark.asyncio
async def test_get_me_profile_no_roles(test_engine):
    """GREEN / TRIANGULATE case 1: user with no roles → empty roles and permissions.

    Verifies that get_me_profile returns a MeResponse with:
      - correct id, email, nombre
      - roles == []
      - permissions == []
    """
    from app.services.auth_service import get_me_profile
    from app.schemas.auth import MeResponse

    factory = await _make_session_factory(test_engine)
    async with factory() as session:
        tenant = await _create_tenant(session)
        user, email = await _create_user(session, tenant.id)
        await session.commit()

    async with factory() as session:
        # Reload user from DB (needed because the session above was closed)
        from app.repositories.usuario_repo import UsuarioRepository
        repo = UsuarioRepository(session, tenant.id)
        user_db = await repo.get_by_id(user.id)

        result = await get_me_profile(user_db, session)

    assert isinstance(result, MeResponse)
    assert result.id == user.id
    assert result.email == email
    assert result.nombre == "Service User"
    assert result.roles == []
    assert result.permissions == []


@pytest.mark.asyncio
async def test_get_me_profile_with_role_and_permission(test_engine):
    """TRIANGULATE case 2: user with a role that has a permission.

    Verifies that get_me_profile returns the assigned role name and
    the effective permission string in the response.
    """
    from app.services.auth_service import get_me_profile
    from app.schemas.auth import MeResponse

    factory = await _make_session_factory(test_engine)
    async with factory() as session:
        tenant = await _create_tenant(session)
        user, email = await _create_user(session, tenant.id)

        # Create a permiso
        from app.models.permiso import Permiso

        p = Permiso()
        p.nombre = "alumnos:ver"
        p.descripcion = "Ver alumnos"
        session.add(p)
        await session.flush()

        # Create a rol with that permiso
        from app.models.rol import Rol, RolPermiso

        r = Rol()
        r.tenant_id = tenant.id
        r.nombre = "docente"
        session.add(r)
        await session.flush()

        rp = RolPermiso()
        rp.rol_id = r.id
        rp.permiso_id = p.id
        session.add(rp)
        await session.flush()

        # Assign rol to user via UsuarioRol + Asignacion
        from app.models.usuario_rol import UsuarioRol

        ur = UsuarioRol()
        ur.usuario_id = user.id
        ur.rol_id = r.id
        session.add(ur)
        await session.flush()

        from app.models.asignacion import Asignacion

        a = Asignacion()
        a.tenant_id = tenant.id
        a.usuario_id = user.id
        a.rol_id = r.id
        a.desde = date.today()
        a.comisiones = []
        session.add(a)

        await session.commit()

    async with factory() as session:
        from app.repositories.usuario_repo import UsuarioRepository
        repo = UsuarioRepository(session, tenant.id)
        user_db = await repo.get_by_id(user.id)

        result = await get_me_profile(user_db, session)

    assert isinstance(result, MeResponse)
    assert "docente" in result.roles
    assert "alumnos:ver" in result.permissions
