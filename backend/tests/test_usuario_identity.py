"""
tests/test_usuario_identity.py — TDD tests for C-07 identity fields on Usuario.

Tests for the new fields added by C-07:
  - UsuarioEstado enum (Activo/Inactivo)
  - nombre, apellidos, estado, facturador (profile fields)
  - dni, cuil, cbu, alias_cbu (PII — must be encrypted at rest)
"""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text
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
        slug=f"id-{uuid.uuid4().hex[:8]}",
        nombre="Identity Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


def _make_usuario(email: str, tenant_id, **kwargs):
    from app.core.security import hash_password, compute_email_lookup_hash
    from app.models.usuario import Usuario

    return Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass123!"),
        tenant_id=tenant_id,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# UsuarioEstado enum
# ---------------------------------------------------------------------------


def test_usuario_estado_enum_values():
    """RED→GREEN: UsuarioEstado has Activo and Inactivo values."""
    from app.models.usuario import UsuarioEstado

    assert UsuarioEstado.activo.value == "Activo"
    assert UsuarioEstado.inactivo.value == "Inactivo"


# ---------------------------------------------------------------------------
# Profile fields — defaults and persistence
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_usuario_default_estado_activo(migrated_session, tenant):
    """GREEN: a new Usuario defaults to estado=Activo."""
    from app.models.usuario import Usuario, UsuarioEstado

    u = _make_usuario("active@example.com", tenant.id)
    migrated_session.add(u)
    await migrated_session.flush()

    assert u.estado == UsuarioEstado.activo


@pytest.mark.asyncio
async def test_usuario_identity_fields_persisted(migrated_session, tenant):
    """GREEN: nombre, apellidos, legajo, facturador, regional are persisted."""
    u = _make_usuario(
        "identity@example.com",
        tenant.id,
        nombre="Juan",
        apellidos="García",
        legajo="LEG-001",
        facturador=True,
        regional="CABA",
    )
    migrated_session.add(u)
    await migrated_session.flush()

    assert u.nombre == "Juan"
    assert u.apellidos == "García"
    assert u.legajo == "LEG-001"
    assert u.facturador is True
    assert u.regional == "CABA"


@pytest.mark.asyncio
async def test_usuario_identity_fields_nullable(migrated_session, tenant):
    """TRIANGULATE: identity fields are nullable — Usuario without them is valid."""
    u = _make_usuario("minimal@example.com", tenant.id)
    migrated_session.add(u)
    await migrated_session.flush()

    assert u.nombre is None
    assert u.apellidos is None
    assert u.legajo is None
    assert u.facturador is False
    assert u.dni is None
    assert u.cuil is None


# ---------------------------------------------------------------------------
# PII fields — encrypted at rest
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pii_fields_decrypted_on_read(migrated_session, tenant):
    """GREEN: dni, cuil, cbu, alias_cbu are returned as plaintext by the ORM."""
    u = _make_usuario(
        "pii@example.com",
        tenant.id,
        dni="12345678",
        cuil="20-12345678-9",
        cbu="0000000000000000000001",
        alias_cbu="mi.alias.cbu",
    )
    migrated_session.add(u)
    await migrated_session.flush()

    assert u.dni == "12345678"
    assert u.cuil == "20-12345678-9"
    assert u.cbu == "0000000000000000000001"
    assert u.alias_cbu == "mi.alias.cbu"


@pytest.mark.asyncio
async def test_pii_stored_as_ciphertext(migrated_session, tenant):
    """TRIANGULATE: PII fields are NOT stored as plaintext in the DB."""
    u = _make_usuario(
        "ciphercheck@example.com",
        tenant.id,
        dni="99887766",
        cuil="27-99887766-3",
    )
    migrated_session.add(u)
    await migrated_session.flush()

    result = await migrated_session.execute(
        text("SELECT dni, cuil FROM usuarios WHERE id = :id"),
        {"id": str(u.id)},
    )
    row = result.one()
    assert "99887766" not in (row[0] or "")
    assert "27-99887766-3" not in (row[1] or "")


@pytest.mark.asyncio
async def test_desactivar_usuario(migrated_session, tenant):
    """TRIANGULATE: estado can be changed to Inactivo."""
    from app.models.usuario import UsuarioEstado

    u = _make_usuario("deactivate@example.com", tenant.id)
    migrated_session.add(u)
    await migrated_session.flush()

    u.estado = UsuarioEstado.inactivo
    await migrated_session.flush()

    assert u.estado == UsuarioEstado.inactivo
