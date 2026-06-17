"""
tests/test_dependencies.py — Security-hardening tests for core/dependencies.py
                              (fix-security-hardening, D-02 + D-03).

D-02: get_current_user rejects inactive users
  3.3 RED  — get_current_user with valid token for estado=inactivo user → 401
  3.6 TRIANGULATE — get_current_user with estado=activo still returns user (no regression)

D-03: get_current_user saves jwt_claims to request.state
  4.2 check — after get_current_user, request.state.jwt_claims is populated

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from unittest.mock import MagicMock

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
        slug=f"dep-test-{uuid.uuid4().hex[:8]}",
        nombre="Dependencies Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario_activo(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario, UsuarioEstado

    email = f"active-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass123!"),
        tenant_id=tenant.id,
        estado=UsuarioEstado.activo,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def usuario_inactivo(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario, UsuarioEstado

    email = f"inactive-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass123!"),
        tenant_id=tenant.id,
        estado=UsuarioEstado.inactivo,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


def _make_request_with_state() -> Request:
    """Build a minimal Request-like object that has a real state attribute."""
    # FastAPI's Request.state is a State object (starlette.datastructures.State)
    # We use a simple mock that supports attribute assignment.
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [],
    }
    req = Request(scope)
    return req


# ---------------------------------------------------------------------------
# D-02: get_current_user estado validation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_current_user_usuario_inactivo_retorna_401(
    migrated_session, usuario_inactivo
):
    """3.3 RED → GREEN: valid token for inactive user → 401 (generic message)."""
    from app.core.dependencies import get_current_user
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=usuario_inactivo.id,
        tenant_id=usuario_inactivo.tenant_id,
        roles=[],
    )
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(
            request=_make_request_with_state(),
            credentials=creds,
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401
    # Generic message — must NOT reveal the user was deactivated
    assert exc_info.value.detail == "Token invalid or expired"


@pytest.mark.asyncio
async def test_get_current_user_usuario_activo_retorna_usuario(
    migrated_session, usuario_activo
):
    """3.6 TRIANGULATE: valid token for active user → returns user without error."""
    from app.core.dependencies import get_current_user
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=usuario_activo.id,
        tenant_id=usuario_activo.tenant_id,
        roles=[],
    )
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    result = await get_current_user(
        request=_make_request_with_state(),
        credentials=creds,
        session=migrated_session,
    )

    assert result.id == usuario_activo.id


# ---------------------------------------------------------------------------
# D-03: get_current_user saves jwt_claims to request.state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_current_user_salva_jwt_claims_en_request_state(
    migrated_session, usuario_activo
):
    """4.2 GREEN: after get_current_user, request.state.jwt_claims is populated."""
    from app.core.dependencies import get_current_user
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=usuario_activo.id,
        tenant_id=usuario_activo.tenant_id,
        roles=[],
    )
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    req = _make_request_with_state()

    await get_current_user(
        request=req,
        credentials=creds,
        session=migrated_session,
    )

    assert hasattr(req.state, "jwt_claims"), "request.state.jwt_claims must be set"
    claims = req.state.jwt_claims
    assert isinstance(claims, dict)
    assert str(usuario_activo.id) == claims.get("sub")
    assert str(usuario_activo.tenant_id) == claims.get("tenant_id")
