"""
tests/test_impersonation_security.py — Security-hardening tests for impersonation (D-03).

After fix-security-hardening, get_impersonation_context reads the JWT claims from
request.state.jwt_claims (set by get_current_user) instead of re-decoding the
Bearer token. This makes impersonation work for both Bearer and HttpOnly cookie paths.

4.1 RED  — impersonation works when token arrives via cookie (no Authorization header)
4.5 TRIANGULATE — impersonation also works when token arrives via Bearer header (backward compat)
4.6 TRIANGULATE — no impersonated_id in claims → ImpersonationContext(actor, impersonated=None)

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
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
        slug=f"imp-sec-{uuid.uuid4().hex[:8]}",
        nombre="Impersonation Security Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def actor(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"actor-sec-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("ActorPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


@pytest_asyncio.fixture
async def target_user(migrated_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"target-sec-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("TargetPass123!"),
        tenant_id=tenant.id,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    return u


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_request_with_cookie(token_str: str) -> Request:
    """Simulate a browser request: token arrives via HttpOnly cookie, no Authorization header."""
    from starlette.testclient import TestClient
    from starlette.datastructures import State

    encoded_cookie = f"access_token={token_str}"
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [
            (b"cookie", encoded_cookie.encode()),
        ],
    }
    req = Request(scope)
    return req


def _make_request_with_bearer(token_str: str) -> Request:
    """Simulate an API client request: token arrives via Authorization: Bearer header."""
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [
            (b"authorization", f"Bearer {token_str}".encode()),
        ],
    }
    req = Request(scope)
    return req


async def _resolve_via_cookie(token_str: str, impersonated_id, session: AsyncSession):
    """Simulate the full dependency chain for a cookie-based request."""
    from app.core.dependencies import get_current_user
    from app.core.impersonation import get_impersonation_context

    req = _make_request_with_cookie(token_str)

    # get_current_user: reads from cookie, sets request.state.jwt_claims
    actor_user = await get_current_user(
        request=req,
        credentials=None,  # No Authorization header — cookie only
        session=session,
    )

    # get_impersonation_context: reads claims from request.state (not re-decoding Bearer)
    ctx = await get_impersonation_context(
        request=req,
        current_user=actor_user,
        session=session,
    )
    return ctx


async def _resolve_via_bearer(token_str: str, session: AsyncSession):
    """Simulate the full dependency chain for a Bearer-based request (backward compat)."""
    from app.core.dependencies import get_current_user
    from app.core.impersonation import get_impersonation_context

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_str)
    req = _make_request_with_bearer(token_str)

    actor_user = await get_current_user(
        request=req,
        credentials=creds,
        session=session,
    )

    ctx = await get_impersonation_context(
        request=req,
        current_user=actor_user,
        session=session,
    )
    return ctx


# ---------------------------------------------------------------------------
# 4.1 RED → GREEN: cookie-based impersonation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonation_via_cookie(migrated_session, actor, target_user, tenant):
    """4.1 RED → GREEN: impersonation works when token arrives via HttpOnly cookie.

    Before the fix, get_impersonation_context checked _bearer_scheme (credentials=None
    when using cookies), so impersonated_id was never read. After the fix, it reads
    request.state.jwt_claims set by get_current_user.
    """
    from app.core.security import create_access_token
    from app.core.impersonation import ImpersonationContext

    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
        impersonated_id=target_user.id,
    )

    ctx = await _resolve_via_cookie(token, target_user.id, migrated_session)

    assert isinstance(ctx, ImpersonationContext)
    assert ctx.actor.id == actor.id
    assert ctx.impersonated is not None
    assert ctx.impersonated.id == target_user.id
    assert ctx.is_impersonating is True


# ---------------------------------------------------------------------------
# 4.5 TRIANGULATE: Bearer-based impersonation still works
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_impersonation_via_bearer(migrated_session, actor, target_user, tenant):
    """4.5 TRIANGULATE: impersonation also works via Bearer header (backward compatibility)."""
    from app.core.security import create_access_token
    from app.core.impersonation import ImpersonationContext

    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
        impersonated_id=target_user.id,
    )

    ctx = await _resolve_via_bearer(token, migrated_session)

    assert isinstance(ctx, ImpersonationContext)
    assert ctx.actor.id == actor.id
    assert ctx.impersonated is not None
    assert ctx.impersonated.id == target_user.id
    assert ctx.is_impersonating is True


# ---------------------------------------------------------------------------
# 4.6 TRIANGULATE: no impersonated_id → returns context without impersonation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_impersonation_when_no_impersonated_id(migrated_session, actor, tenant):
    """4.6 TRIANGULATE: token without impersonated_id → ImpersonationContext(actor, impersonated=None)."""
    from app.core.security import create_access_token
    from app.core.impersonation import ImpersonationContext

    # Regular access token — no impersonated_id
    token = create_access_token(
        user_id=actor.id,
        tenant_id=actor.tenant_id,
        roles=[],
    )

    ctx = await _resolve_via_cookie(token, None, migrated_session)

    assert isinstance(ctx, ImpersonationContext)
    assert ctx.actor.id == actor.id
    assert ctx.impersonated is None
    assert ctx.is_impersonating is False
