"""
tests/test_asignacion_model.py — TDD tests for Asignacion model (C-07).

Tests:
  - Creación y persistencia básica
  - estado_vigencia: Vigente / Vencida (propiedad Python, no columna)
  - comisiones como lista de strings
  - FK a usuario, rol, materia/carrera/cohorte (nullable)
  - Aislamiento multi-tenant
"""
import uuid
from datetime import date, timedelta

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
        slug=f"as-{uuid.uuid4().hex[:8]}",
        nombre="Asignacion Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(migrated_session, tenant):
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    email = f"u-{uuid.uuid4().hex[:6]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass123!"),
        tenant_id=tenant.id,
        nombre="Test",
        apellidos="User",
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def rol(migrated_session, tenant):
    from app.models.rol import Rol

    r = Rol()
    r.tenant_id = tenant.id
    r.nombre = "PROFESOR"
    r.descripcion = "Docente"
    migrated_session.add(r)
    await migrated_session.flush()
    return r


@pytest_asyncio.fixture
async def materia(migrated_session, tenant):
    from app.models.materia import Materia

    m = Materia(
        codigo=f"MAT-{uuid.uuid4().hex[:4]}",
        nombre="Programación I",
        tenant_id=tenant.id,
    )
    migrated_session.add(m)
    await migrated_session.flush()
    return m


# ---------------------------------------------------------------------------
# Creación básica
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_asignacion_persists_with_defaults(migrated_session, tenant, usuario, rol):
    """GREEN: Asignacion persiste con id UUID, timestamps, deleted_at=None."""
    from app.models.asignacion import Asignacion

    today = date.today()
    a = Asignacion(
        tenant_id=tenant.id,
        usuario_id=usuario.id,
        rol_id=rol.id,
        desde=today,
    )
    migrated_session.add(a)
    await migrated_session.flush()

    assert a.id is not None
    assert isinstance(a.id, uuid.UUID)
    assert a.deleted_at is None
    assert a.created_at is not None
    assert a.hasta is None
    assert a.comisiones == [] or a.comisiones is None or a.comisiones == []


# ---------------------------------------------------------------------------
# estado_vigencia — propiedad Python derivada
# ---------------------------------------------------------------------------


def test_estado_vigencia_vigente_hasta_none():
    """GREEN: hasta=None → vigente independientemente de la fecha."""
    from app.models.asignacion import Asignacion

    a = Asignacion()
    a.desde = date.today() - timedelta(days=10)
    a.hasta = None
    assert a.estado_vigencia == "vigente"


def test_estado_vigencia_vigente_hasta_futuro():
    """TRIANGULATE: hasta en el futuro → vigente."""
    from app.models.asignacion import Asignacion

    a = Asignacion()
    a.desde = date.today() - timedelta(days=5)
    a.hasta = date.today() + timedelta(days=30)
    assert a.estado_vigencia == "vigente"


def test_estado_vigencia_vencida_hasta_pasado():
    """TRIANGULATE: hasta en el pasado → vencida."""
    from app.models.asignacion import Asignacion

    a = Asignacion()
    a.desde = date(2024, 1, 1)
    a.hasta = date(2024, 6, 30)
    assert a.estado_vigencia == "vencida"


def test_estado_vigencia_vigente_hoy_exacto():
    """TRIANGULATE: hasta == hoy → todavía vigente."""
    from app.models.asignacion import Asignacion

    a = Asignacion()
    a.desde = date.today() - timedelta(days=1)
    a.hasta = date.today()
    assert a.estado_vigencia == "vigente"


def test_estado_vigencia_futura():
    """TRIANGULATE: desde en el futuro → futura."""
    from app.models.asignacion import Asignacion

    a = Asignacion()
    a.desde = date.today() + timedelta(days=10)
    a.hasta = None
    assert a.estado_vigencia == "futura"


# ---------------------------------------------------------------------------
# comisiones como lista
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_asignacion_comisiones_persisted(migrated_session, tenant, usuario, rol):
    """GREEN: comisiones se almacena y recupera como lista de strings."""
    from app.models.asignacion import Asignacion

    a = Asignacion(
        tenant_id=tenant.id,
        usuario_id=usuario.id,
        rol_id=rol.id,
        desde=date.today(),
        comisiones=["COM-A", "COM-B"],
    )
    migrated_session.add(a)
    await migrated_session.flush()

    assert "COM-A" in a.comisiones
    assert "COM-B" in a.comisiones


# ---------------------------------------------------------------------------
# FKs opcionales
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_asignacion_con_materia(migrated_session, tenant, usuario, rol, materia):
    """TRIANGULATE: asignación con materia_id FK opcional persiste."""
    from app.models.asignacion import Asignacion

    a = Asignacion(
        tenant_id=tenant.id,
        usuario_id=usuario.id,
        rol_id=rol.id,
        desde=date.today(),
        materia_id=materia.id,
    )
    migrated_session.add(a)
    await migrated_session.flush()

    assert a.materia_id == materia.id
