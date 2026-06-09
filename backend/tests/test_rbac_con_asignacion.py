"""
tests/test_rbac_con_asignacion.py — RBAC con vigencia temporal via Asignacion (C-07, Task 9.5).

Valida:
  - Asignacion vigente (sin hasta) → permiso resuelto
  - Asignacion vencida (hasta ayer) → permiso NO resuelto
  - Asignacion futura (desde mañana) → permiso NO resuelto
  - Asignacion hasta hoy → vigente (edge case)
  - Asignacion soft-deleted → permiso NO resuelto

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.asignacion import Asignacion
from app.repositories.rol_repo import RolRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine, all_tables) -> AsyncSession:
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


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"rbac-asig-{uuid.uuid4().hex[:8]}",
        nombre="RBAC Asignacion Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"rbac-asig-u-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def permiso_y_rol(db_session, tenant):
    """Crea un permiso 'test:accion' y un rol con ese permiso."""
    from app.models.permiso import Permiso
    from app.models.rol import Rol, RolPermiso

    p = Permiso(nombre="test:accion")
    db_session.add(p)
    await db_session.flush()

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.flush()

    rp = RolPermiso(rol_id=r.id, permiso_id=p.id)
    db_session.add(rp)
    await db_session.flush()

    return p, r


async def _make_asignacion(db_session, tenant, usuario, rol, *, desde=None, hasta=None):
    hoy = date.today()
    a = Asignacion(
        tenant_id=tenant.id,
        usuario_id=usuario.id,
        rol_id=rol.id,
        desde=desde or hoy,
        hasta=hasta,
        comisiones=[],
    )
    db_session.add(a)
    await db_session.flush()
    return a


# ---------------------------------------------------------------------------
# Tests: vigencia temporal en RBAC
# ---------------------------------------------------------------------------


class TestRBACConVigencia:
    """Validar que get_permisos_efectivos respeta vigencia de Asignacion."""

    @pytest.mark.asyncio
    async def test_asignacion_sin_hasta_otorga_permiso(self, db_session, tenant, usuario, permiso_y_rol):
        _, rol = permiso_y_rol
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert "test:accion" in permisos

    @pytest.mark.asyncio
    async def test_asignacion_vencida_no_otorga_permiso(self, db_session, tenant, usuario, permiso_y_rol):
        _, rol = permiso_y_rol
        ayer = date.today() - timedelta(days=1)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=ayer)
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert "test:accion" not in permisos

    @pytest.mark.asyncio
    async def test_asignacion_futura_no_otorga_permiso(self, db_session, tenant, usuario, permiso_y_rol):
        _, rol = permiso_y_rol
        manana = date.today() + timedelta(days=1)
        await _make_asignacion(db_session, tenant, usuario, rol, desde=manana)
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert "test:accion" not in permisos

    @pytest.mark.asyncio
    async def test_asignacion_hasta_hoy_es_vigente(self, db_session, tenant, usuario, permiso_y_rol):
        _, rol = permiso_y_rol
        hoy = date.today()
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=hoy)
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert "test:accion" in permisos

    @pytest.mark.asyncio
    async def test_asignacion_soft_deleted_no_otorga_permiso(self, db_session, tenant, usuario, permiso_y_rol):
        from datetime import datetime, timezone

        _, rol = permiso_y_rol
        a = await _make_asignacion(db_session, tenant, usuario, rol)
        a.deleted_at = datetime.now(timezone.utc)
        db_session.add(a)
        await db_session.flush()
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert "test:accion" not in permisos

    @pytest.mark.asyncio
    async def test_sin_asignaciones_retorna_set_vacio(self, db_session, tenant, usuario):
        repo = RolRepository(db_session, tenant.id)

        permisos = await repo.get_permisos_efectivos(usuario.id)

        assert permisos == set()
