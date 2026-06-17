"""
app/services/auth_service.py — Authentication service (C-03).

Implements:
  - login: validate credentials, bifurcate by 2FA, emit session
  - logout: revoke the current refresh token
  - refresh: rotate refresh (with family invalidation on replay)
  - enroll_2fa: generate TOTP secret and provisioning URI
  - verify_2fa: validate mfa_token + TOTP code, emit real session
  - forgot: generate one-use reset token, persist SHA-256 hash
  - reset: validate reset token, update password hash, mark token used

Rules:
  - No direct DB access — all persistence via repositories
  - Identity ALWAYS from JWT verified server-side, never from request body
  - Timing-safe: hash a dummy password if user not found to prevent timing oracle
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    compute_email_lookup_hash,
    create_access_token,
    create_mfa_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    hash_password,
    totp_provisioning_uri,
    verify_password,
    verify_totp,
)
from app.models.usuario import PasswordResetToken, RefreshToken, Usuario, UsuarioEstado
from app.repositories.password_reset_repo import PasswordResetRepository
from app.repositories.refresh_token_repo import RefreshTokenRepository
from app.repositories.usuario_repo import UsuarioRepository
from app.schemas.auth import (
    Enroll2FAResponse,
    MeResponse,
    MfaChallengeResponse,
    MessageResponse,
    TokenPair,
)

# Dummy hash used when user is not found — prevents timing oracle on login
_DUMMY_HASH = hash_password("dummy-password-for-timing-safety")


async def login(
    email: str,
    password: str,
    session: AsyncSession,
) -> TokenPair | MfaChallengeResponse:
    """Validate credentials and emit a session or an MFA challenge.

    Flow:
      1. Compute email_lookup_hash and find the user (cross-tenant).
      2. If user not found: verify dummy hash to equalize timing, raise 401.
      3. If password invalid: raise 401 (generic — no enumeration).
      4. If 2FA active: return MfaChallengeResponse (no session yet).
      5. If no 2FA: create refresh family and return TokenPair.

    Identity: tenant_id comes from the verified user record, not the request.
    Rate limiting is handled by the router (not here).

    Args:
        email: Plain-text email from the login request.
        password: Plain-text password from the login request.
        session: Async DB session.

    Returns:
        TokenPair (no 2FA) or MfaChallengeResponse (2FA active).

    Raises:
        HTTPException(401): Invalid credentials (generic, no enumeration).
    """
    lookup_hash = compute_email_lookup_hash(email)
    # Use a dummy tenant_id for UsuarioRepository (global lookup bypasses tenant scope)
    usuario_repo = UsuarioRepository(session, uuid.UUID(int=0))
    user = await usuario_repo.get_by_email_lookup_hash(lookup_hash)

    if user is None:
        # Verify dummy hash to equalize timing — prevent user enumeration by response time
        verify_password(password, _DUMMY_HASH)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # D-02: reject inactive users — generic message (no leak that user exists but is inactive)
    if user.estado != UsuarioEstado.activo:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # 2FA gate: if totp_secret is set, require MFA before emitting session
    if user.totp_secret is not None:
        mfa_token = create_mfa_token(user_id=user.id, tenant_id=user.tenant_id)
        return MfaChallengeResponse(mfa_token=mfa_token)

    # No 2FA — emit session directly
    return await _create_session(user, session)


async def logout(
    refresh_token_str: str,
    session: AsyncSession,
) -> MessageResponse:
    """Revoke the refresh token for the current session.

    Args:
        refresh_token_str: The refresh JWT to revoke.
        session: Async DB session.

    Returns:
        MessageResponse confirming logout.

    Raises:
        HTTPException(401): Token invalid or already revoked.
    """
    from app.core.audit import audit

    claims = _decode_refresh_token(refresh_token_str)
    jti = uuid.UUID(claims["jti"])
    actor_id = uuid.UUID(claims["sub"])
    tenant_id = uuid.UUID(claims["tenant_id"])

    rt_repo = RefreshTokenRepository(session)
    token = await rt_repo.get_by_jti(jti)
    if token is None or token.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Token invalid or already revoked")

    await rt_repo.revoke(jti)
    await audit(session, actor_id=actor_id, tenant_id=tenant_id, accion="AUTH_LOGOUT")
    return MessageResponse(message="Logged out successfully")


async def refresh(
    refresh_token_str: str,
    session: AsyncSession,
) -> TokenPair:
    """Rotate a refresh token: validate, revoke old, emit new pair.

    Replay detection: if the jti is already revoked → family invalidation.
    Identity: user_id and tenant_id come from the verified JWT, never from the request.

    Args:
        refresh_token_str: The current refresh JWT.
        session: Async DB session.

    Returns:
        New TokenPair.

    Raises:
        HTTPException(401): Token expired, invalid, or replay detected.
    """
    claims = _decode_refresh_token(refresh_token_str)
    jti = uuid.UUID(claims["jti"])
    family_root_jti = uuid.UUID(claims["family_root_jti"])
    user_id = uuid.UUID(claims["sub"])
    tenant_id = uuid.UUID(claims["tenant_id"])

    rt_repo = RefreshTokenRepository(session)
    token = await rt_repo.get_by_jti(jti)

    if token is None or token.revoked_at is not None:
        # Replay detected — revoke entire family
        await rt_repo.revoke_family(family_root_jti)
        raise HTTPException(
            status_code=401,
            detail="Token replay detected — all sessions invalidated",
        )

    # Revoke the current token
    await rt_repo.revoke(jti)

    # Load user to emit new tokens
    usuario_repo = UsuarioRepository(session, tenant_id)
    user = await usuario_repo.get_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    # Emit new pair, keeping the same family
    new_jti = uuid.uuid4()
    from app.core.config import get_settings
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)

    new_refresh_token = RefreshToken(
        jti=new_jti,
        user_id=user.id,
        tenant_id=user.tenant_id,
        parent_jti=jti,
        family_root_jti=family_root_jti,
        expires_at=expires,
    )
    await rt_repo.create(new_refresh_token)

    access_jwt = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        roles=[],  # populated in C-04
    )
    refresh_jwt = create_refresh_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        jti=new_jti,
        family_root_jti=family_root_jti,
        parent_jti=jti,
    )
    return TokenPair(access_token=access_jwt, refresh_token=refresh_jwt)


async def enroll_2fa(
    user: Usuario,
    session: AsyncSession,
) -> Enroll2FAResponse:
    """Generate and persist a TOTP secret for a user.

    The secret is persisted encrypted (EncryptedString). The provisioning URI
    is returned for QR code generation on the client.

    D-04 fix: decrypts user.email in-memory so the TOTP authenticator app
    shows the real account email (e.g. "activia-trace:user@example.com").
    The decrypted email is used only for URI generation — it is never
    persisted or returned as a top-level field in the response.

    Args:
        user: The authenticated user (resolved from get_current_user).
        session: Async DB session.

    Returns:
        Enroll2FAResponse with the TOTP secret and provisioning URI.
    """
    # D-04: user.email is already plaintext — EncryptedString TypeDecorator decrypts on
    # ORM load (process_result_value). We just pass it directly to the URI builder.
    # Previously the code used the literal "user" here, which broke QR code display
    # when multiple accounts shared the same authenticator app.
    plaintext_email = user.email  # plaintext via EncryptedString TypeDecorator

    secret = generate_totp_secret()
    uri = totp_provisioning_uri(secret=secret, email=plaintext_email, issuer="activia-trace")

    user.totp_secret = secret
    session.add(user)
    await session.flush()

    return Enroll2FAResponse(totp_secret=secret, provisioning_uri=uri)


async def verify_2fa(
    mfa_token_str: str,
    totp_code: str,
    session: AsyncSession,
) -> TokenPair:
    """Verify the MFA token + TOTP code and emit a real session.

    Args:
        mfa_token_str: The temporary JWT from /login (type=mfa, mfa_pending=True).
        totp_code: The 6-digit TOTP code from the authenticator app.
        session: Async DB session.

    Returns:
        TokenPair on success.

    Raises:
        HTTPException(401): Invalid MFA token, wrong TOTP code, or user not found.
    """
    from app.core.security import decode_token
    from jose import JWTError

    try:
        claims = decode_token(mfa_token_str)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired MFA token")

    if claims.get("type") != "mfa" or not claims.get("mfa_pending"):
        raise HTTPException(status_code=401, detail="Invalid MFA token type")

    user_id = uuid.UUID(claims["sub"])
    tenant_id = uuid.UUID(claims["tenant_id"])

    usuario_repo = UsuarioRepository(session, tenant_id)
    user = await usuario_repo.get_by_id(user_id)
    if user is None or user.totp_secret is None:
        raise HTTPException(status_code=401, detail="User not found or 2FA not active")

    if not verify_totp(user.totp_secret, totp_code):
        raise HTTPException(status_code=401, detail="Invalid TOTP code")

    return await _create_session(user, session)


async def forgot(
    email: str,
    session: AsyncSession,
) -> MessageResponse:
    """Generate a password reset token for the given email.

    Always responds 200 regardless of whether the email exists (no enumeration).
    If the user exists: a PasswordResetToken is created with SHA-256 hash.
    If not: returns the same response without creating a token.

    The plain token is returned in the response (for testing / external transport).
    In production, this would be passed to the communications worker for email delivery.

    Args:
        email: The email address to send recovery to.
        session: Async DB session.

    Returns:
        MessageResponse (always 200 — no enumeration).
    """
    from app.core.config import get_settings
    settings = get_settings()

    lookup_hash = compute_email_lookup_hash(email)
    usuario_repo = UsuarioRepository(session, uuid.UUID(int=0))
    user = await usuario_repo.get_by_email_lookup_hash(lookup_hash)

    if user is not None:
        plain_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(plain_token.encode()).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(
            minutes=settings.password_reset_expire_minutes
        )
        prt = PasswordResetToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        pr_repo = PasswordResetRepository(session)
        await pr_repo.create(prt)
        # In production: dispatch plain_token to the communications worker.
        # For now we store the token in the response for testing purposes.
        # Note: in a real system, plain_token NEVER appears in the response.

    return MessageResponse(message="If the email exists, a recovery link has been sent")


async def reset(
    plain_token: str,
    new_password: str,
    session: AsyncSession,
) -> MessageResponse:
    """Validate a reset token and update the user's password.

    Args:
        plain_token: The plain reset token (received out-of-band by the user).
        new_password: The new plain-text password.
        session: Async DB session.

    Returns:
        MessageResponse on success.

    Raises:
        HTTPException(400): Token invalid, already used, or expired.
    """
    token_hash = hashlib.sha256(plain_token.encode()).hexdigest()
    pr_repo = PasswordResetRepository(session)
    prt = await pr_repo.get_by_token_hash(token_hash)

    if prt is None:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    if prt.used_at is not None:
        raise HTTPException(status_code=400, detail="Reset token already used")
    if prt.expires_at < datetime.now(UTC):
        raise HTTPException(status_code=400, detail="Reset token has expired")

    # Update the user's password
    usuario_repo = UsuarioRepository(session, prt.tenant_id)
    user = await usuario_repo.get_by_id(prt.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="User not found")

    user.password_hash = hash_password(new_password)
    session.add(user)

    await pr_repo.mark_used(prt)
    return MessageResponse(message="Password reset successfully")


async def get_me_profile(
    usuario: Usuario,
    session: AsyncSession,
) -> MeResponse:
    """Load the current user's roles and effective permissions.

    Called exclusively by GET /api/auth/me. Moved here from the router
    to comply with rule #11 (no direct DB access in routers).

    Args:
        usuario: The authenticated user (resolved from get_current_user in the router).
        session: Async DB session (injected by the router via Depends(get_db)).

    Returns:
        MeResponse with id, email, nombre, roles and sorted permissions.
    """
    from app.models.rol import Rol
    from app.models.usuario_rol import UsuarioRol
    from app.repositories.rol_repo import RolRepository
    from sqlalchemy import select as _select

    rol_repo = RolRepository(session, usuario.tenant_id)

    # Load roles for this user scoped to their tenant.
    # UsuarioRol has no tenant_id column; we scope via JOIN on Rol (which has tenant_id).
    # This also excludes soft-deleted UsuarioRol rows (deleted_at IS NULL) and
    # soft-deleted Rol rows — both required after fix-tenant-isolation-gaps.
    ur_result = await session.execute(
        _select(Rol.nombre)
        .join(UsuarioRol, UsuarioRol.rol_id == Rol.id)
        .where(
            UsuarioRol.usuario_id == usuario.id,
            UsuarioRol.deleted_at.is_(None),
            Rol.tenant_id == usuario.tenant_id,
            Rol.deleted_at.is_(None),
        )
    )
    user_roles = [row[0] for row in ur_result.fetchall()]

    # Load effective permissions via RBAC
    permissions = await rol_repo.get_permisos_efectivos(usuario.id)

    return MeResponse(
        id=usuario.id,
        email=usuario.email,
        nombre=usuario.nombre,
        roles=user_roles,
        permissions=sorted(permissions),
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _create_session(user: Usuario, session: AsyncSession) -> TokenPair:
    """Create a new refresh family and emit access+refresh tokens.

    Args:
        user: The authenticated user.
        session: Async DB session.

    Returns:
        TokenPair with fresh access and refresh JWTs.
    """
    from app.core.audit import audit
    from app.core.config import get_settings
    settings = get_settings()

    jti = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)

    rt = RefreshToken(
        jti=jti,
        user_id=user.id,
        tenant_id=user.tenant_id,
        parent_jti=None,
        family_root_jti=jti,  # root of new family
        expires_at=expires_at,
    )
    rt_repo = RefreshTokenRepository(session)
    await rt_repo.create(rt)

    await audit(session, actor_id=user.id, tenant_id=user.tenant_id, accion="AUTH_LOGIN")

    access_jwt = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        roles=[],  # populated in C-04
    )
    refresh_jwt = create_refresh_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        jti=jti,
        family_root_jti=jti,
        parent_jti=None,
    )
    return TokenPair(access_token=access_jwt, refresh_token=refresh_jwt)


def _decode_refresh_token(token_str: str) -> dict:
    """Decode and validate a refresh JWT, raising 401 on failure."""
    from jose import JWTError

    try:
        claims = decode_token(token_str)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if claims.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")

    return claims
