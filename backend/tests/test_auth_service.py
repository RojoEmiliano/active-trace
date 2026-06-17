"""
tests/test_auth_service.py — Security-hardening tests for auth_service (fix-security-hardening).

D-02: validate usuario.estado on login
  3.1 RED  — login with estado=inactivo raises 401 with generic message
  3.5 TRIANGULATE — login with estado=activo still works (no regression)

D-04: enroll_2fa uses the real decrypted email in the TOTP URI
  5.1 RED  — enroll_2fa URI contains the real user email (not literal "user")
  5.3 TRIANGULATE — URI has correct otpauth format
  5.4 TRIANGULATE — decrypted email is NOT returned in the response body

All tests use real PostgreSQL. Requires DATABASE_URL_TEST.
"""
from __future__ import annotations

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
        slug=f"auth-svc-{uuid.uuid4().hex[:8]}",
        nombre="Auth Service Test Tenant",
        estado=TenantEstado.activo,
    )
    migrated_session.add(t)
    await migrated_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario_activo(migrated_session, tenant):
    """Active user — login should succeed."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario, UsuarioEstado

    email = f"activo-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("CorrectPass123!"),
        tenant_id=tenant.id,
        estado=UsuarioEstado.activo,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    u._plain_email = email
    return u


@pytest_asyncio.fixture
async def usuario_inactivo(migrated_session, tenant):
    """Inactive user — login must be rejected even with correct password."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario, UsuarioEstado

    email = f"inactivo-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("CorrectPass123!"),
        tenant_id=tenant.id,
        estado=UsuarioEstado.inactivo,
    )
    migrated_session.add(u)
    await migrated_session.flush()
    u._plain_email = email
    return u


# ---------------------------------------------------------------------------
# D-02: estado validation on login
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_usuario_inactivo_retorna_401(migrated_session, usuario_inactivo):
    """3.1 RED → GREEN: login with estado=inactivo raises 401 with generic message.

    The message must NOT reveal that the user is inactive (generic 'Invalid credentials').
    """
    from app.services import auth_service

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.login(
            email=usuario_inactivo._plain_email,
            password="CorrectPass123!",
            session=migrated_session,
        )

    assert exc_info.value.status_code == 401
    # Generic message — must NOT reveal user exists but is inactive
    assert exc_info.value.detail == "Invalid credentials"


@pytest.mark.asyncio
async def test_login_usuario_activo_sigue_funcionando(migrated_session, usuario_activo):
    """3.5 TRIANGULATE: login with estado=activo works normally (no regression)."""
    from app.schemas.auth import TokenPair
    from app.services import auth_service

    result = await auth_service.login(
        email=usuario_activo._plain_email,
        password="CorrectPass123!",
        session=migrated_session,
    )

    assert isinstance(result, TokenPair)
    assert result.access_token
    assert result.refresh_token


# ---------------------------------------------------------------------------
# D-04: enroll_2fa uses real email in TOTP URI
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_enroll_2fa_uri_contiene_email_real(migrated_session, usuario_activo):
    """5.1 RED → GREEN: enroll_2fa URI must contain the real decrypted email, not 'user'.

    The `@` in the email is URL-encoded as `%40` in the URI path — that's expected.
    We check both the plaintext and URL-encoded forms.
    """
    from urllib.parse import unquote
    from app.services import auth_service

    result = await auth_service.enroll_2fa(
        user=usuario_activo,
        session=migrated_session,
    )

    plain_email = usuario_activo._plain_email
    # The URI may URL-encode the '@' → '%40'; unquote before checking
    uri_decoded = unquote(result.provisioning_uri)
    assert plain_email in uri_decoded, (
        f"Expected email {plain_email!r} in URI (decoded), got {uri_decoded!r}"
    )
    # Verify it's NOT using the old literal "user" string as account name
    # The path looks like: otpauth://totp/<issuer>:<account>?...
    uri_path = result.provisioning_uri.split("?")[0]
    uri_path_decoded = unquote(uri_path)
    assert uri_path_decoded != f"otpauth://totp/activia-trace:user", (
        f"URI path must not use literal 'user' as account: {uri_path_decoded!r}"
    )


@pytest.mark.asyncio
async def test_enroll_2fa_uri_formato_correcto(migrated_session, usuario_activo):
    """5.3 TRIANGULATE: provisioning_uri has correct otpauth://totp/ format."""
    from urllib.parse import unquote
    from app.services import auth_service

    result = await auth_service.enroll_2fa(
        user=usuario_activo,
        session=migrated_session,
    )

    uri = result.provisioning_uri
    plain_email = usuario_activo._plain_email
    uri_decoded = unquote(uri)

    assert uri.startswith("otpauth://totp/"), f"URI must start with otpauth://totp/, got {uri!r}"
    assert "activia-trace" in uri, f"Issuer 'activia-trace' missing from URI: {uri!r}"
    assert plain_email in uri_decoded, f"Email {plain_email!r} missing from URI (decoded): {uri_decoded!r}"
    assert "secret=" in uri, f"'secret=' query param missing from URI: {uri!r}"


@pytest.mark.asyncio
async def test_enroll_2fa_email_desencriptado_no_en_response(migrated_session, usuario_activo):
    """5.4 TRIANGULATE: response body contains only totp_secret and provisioning_uri.

    The decrypted email is embedded in the URI (expected) but must not appear as a
    separate top-level field in the response.
    """
    from app.schemas.auth import Enroll2FAResponse
    from app.services import auth_service

    result = await auth_service.enroll_2fa(
        user=usuario_activo,
        session=migrated_session,
    )

    assert isinstance(result, Enroll2FAResponse)
    # The response schema has exactly two fields: totp_secret and provisioning_uri.
    # Verify via model_fields that no extra email field leaked in.
    response_fields = set(Enroll2FAResponse.model_fields.keys())
    assert "email" not in response_fields, (
        f"Decrypted email must not appear as top-level field. Fields: {response_fields}"
    )
    # Also confirm the response attributes don't contain the raw email
    assert not hasattr(result, "email"), "Response must not have an 'email' attribute"
