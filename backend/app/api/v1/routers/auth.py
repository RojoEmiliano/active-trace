"""
api/v1/routers/auth.py — Authentication endpoints (C-03) + Impersonation (C-05).

Endpoints (C-03):
  POST /api/auth/login         — anonymous, rate-limited
  POST /api/auth/refresh       — anonymous
  POST /api/auth/logout        — requires get_current_user
  POST /api/auth/2fa/enroll    — requires get_current_user
  POST /api/auth/2fa/verify    — anonymous
  POST /api/auth/forgot        — anonymous
  POST /api/auth/reset         — anonymous

Endpoints (C-05):
  POST /api/auth/impersonar/finalizar   — requires get_current_user (MUST be before {target_id})
  POST /api/auth/impersonar/{target_id} — requires impersonacion:usar permission

Rules:
  - Router ONLY does Pydantic validation + delegation to service.
  - NO business logic in the router.
  - Identity and tenant ALWAYS from the verified JWT (get_current_user or token claims).
  - Rate limiting applied on /login before credential validation.
  - Impersonation: /finalizar MUST be declared BEFORE /{target_id} to avoid route collision.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.config import get_settings
from app.core.dependencies import get_current_user, get_db
from app.core.impersonation import get_impersonation_context
from app.core.permissions import require_permission
from app.core.rate_limit import check_login_rate_limit, get_client_ip, record_failed_login
from app.core.security import create_access_token, decode_token
from app.models.usuario import Usuario
from app.schemas.auth import (
    Enroll2FAResponse,
    ForgotRequest,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    MfaChallengeResponse,
    MessageResponse,
    RefreshRequest,
    ResetRequest,
    TokenPair,
    Verify2FARequest,
)
from app.schemas.impersonacion import TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ---------------------------------------------------------------------------
# Cookie helpers
# ---------------------------------------------------------------------------

def _set_auth_cookies(response: Response, tokens: "TokenPair") -> None:
    """Write access_token and refresh_token as HttpOnly cookies.

    - secure=True only in production (allows local dev over HTTP).
    - samesite="strict" mitigates CSRF without a separate CSRF token.
    - refresh_token path is restricted to /api/auth/refresh so the browser
      only sends it on rotation requests (defence-in-depth).
    """
    settings = get_settings()
    is_production = settings.app_env == "production"

    response.set_cookie(
        key="access_token",
        value=tokens.access_token,
        httponly=True,
        samesite="strict",
        secure=is_production,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        samesite="strict",
        secure=is_production,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/auth/refresh",
    )


def _clear_auth_cookies(response: Response) -> None:
    """Delete both auth cookies (logout)."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/api/auth/refresh")


# ---------------------------------------------------------------------------
# POST /api/auth/login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=TokenPair | MfaChallengeResponse,
    summary="Login with email + password",
    description=(
        "Validates credentials (Argon2id). If 2FA is active, returns an mfa_token "
        "challenge. Otherwise returns an access+refresh pair. "
        "Tokens are also set as HttpOnly cookies (SameSite=Strict) for browser clients. "
        "Rate-limited: 5 failed attempts / 60s per (IP, email)."
    ),
)
async def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    session: AsyncSession = Depends(get_db),
) -> TokenPair | MfaChallengeResponse:
    """Authenticate user and emit session or MFA challenge.

    On success (full token pair): sets access_token and refresh_token as HttpOnly
    cookies in addition to returning them in the response body. MFA challenges do
    not set cookies — the real tokens are set after /2fa/verify.
    """
    ip = get_client_ip(request, get_settings())

    # Rate limit check — before credential validation
    check_login_rate_limit(ip, body.email)

    from fastapi import HTTPException

    try:
        result = await auth_service.login(
            email=body.email,
            password=body.password,
            session=session,
        )
        # Commit on success
        await session.commit()

        # Set cookies only for full token pairs (not MFA challenges)
        if isinstance(result, TokenPair):
            _set_auth_cookies(response, result)

        return result
    except HTTPException as exc:
        if exc.status_code == 401:
            record_failed_login(ip, body.email)
        raise


# ---------------------------------------------------------------------------
# POST /api/auth/refresh
# ---------------------------------------------------------------------------


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Rotate a refresh token",
    description=(
        "Validates the refresh token, revokes it and emits a new access+refresh pair. "
        "The refresh token is read from the HttpOnly cookie if present; falls back to "
        "the request body for API clients. Replaying a revoked token triggers family invalidation."
    ),
)
async def refresh(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    session: AsyncSession = Depends(get_db),
) -> TokenPair:
    """Rotate the refresh token.

    Token source priority:
      1. HttpOnly cookie refresh_token (browser clients)
      2. Request body refresh_token (API clients / tests)

    IMPORTANT: We commit before raising on replay so family invalidation is persisted.
    Without committing, the family revocation would be rolled back by the session cleanup.
    """
    from fastapi import HTTPException

    # Resolve the refresh token: cookie first, body fallback
    refresh_token_str = request.cookies.get("refresh_token")
    if not refresh_token_str:
        if body is None or not body.refresh_token:
            raise HTTPException(status_code=401, detail="Refresh token required")
        refresh_token_str = body.refresh_token

    try:
        result = await auth_service.refresh(
            refresh_token_str=refresh_token_str,
            session=session,
        )
        await session.commit()

        # Update cookies with the new token pair
        _set_auth_cookies(response, result)

        return result
    except HTTPException as exc:
        # Commit any pending writes (e.g., family invalidation revocations)
        # before re-raising so the DB reflects the security action.
        try:
            await session.commit()
        except Exception:
            await session.rollback()
        raise


# ---------------------------------------------------------------------------
# POST /api/auth/logout
# ---------------------------------------------------------------------------


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke the current session's refresh token",
    description=(
        "Requires a valid access token. Revokes the provided refresh token. "
        "Also clears the HttpOnly auth cookies for browser clients."
    ),
)
async def logout(
    request: Request,
    response: Response,
    body: LogoutRequest | None = None,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Revoke the refresh token for the current session and clear auth cookies.

    Token source priority:
      1. HttpOnly cookie refresh_token (browser clients)
      2. Request body refresh_token (API clients / tests)
    """
    # Resolve the refresh token: cookie first, body fallback
    refresh_token_str = request.cookies.get("refresh_token")
    if not refresh_token_str:
        if body is None or not body.refresh_token:
            raise HTTPException(status_code=422, detail="Refresh token required")
        refresh_token_str = body.refresh_token

    result = await auth_service.logout(
        refresh_token_str=refresh_token_str,
        session=session,
    )
    await session.commit()

    # Clear auth cookies for browser clients
    _clear_auth_cookies(response)

    return result


# ---------------------------------------------------------------------------
# GET /api/auth/me
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Get current user profile and permissions",
    description=(
        "Returns the authenticated user's profile (id, email, nombre) plus "
        "their effective roles and permissions for the current tenant. "
        "Requires a valid access token."
    ),
)
async def me(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MeResponse:
    """Return the current user's profile, roles, and effective permissions."""
    return await auth_service.get_me_profile(current_user, session)


# ---------------------------------------------------------------------------
# POST /api/auth/2fa/enroll
# ---------------------------------------------------------------------------


@router.post(
    "/2fa/enroll",
    response_model=Enroll2FAResponse,
    summary="Enroll in TOTP 2FA",
    description=(
        "Generates a TOTP secret for the authenticated user, persists it encrypted, "
        "and returns the provisioning URI for QR code generation."
    ),
)
async def enroll_2fa(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Enroll2FAResponse:
    """Generate and persist a TOTP secret for the current user."""
    result = await auth_service.enroll_2fa(user=current_user, session=session)
    await session.commit()
    return result


# ---------------------------------------------------------------------------
# POST /api/auth/2fa/verify
# ---------------------------------------------------------------------------


@router.post(
    "/2fa/verify",
    response_model=TokenPair,
    summary="Complete MFA verification and get session",
    description=(
        "Verifies the mfa_token (from /login) + TOTP code. "
        "Emits access+refresh pair on success and sets HttpOnly cookies."
    ),
)
async def verify_2fa(
    response: Response,
    body: Verify2FARequest,
    session: AsyncSession = Depends(get_db),
) -> TokenPair:
    """Verify the MFA challenge and emit a real session with HttpOnly cookies."""
    result = await auth_service.verify_2fa(
        mfa_token_str=body.mfa_token,
        totp_code=body.totp_code,
        session=session,
    )
    await session.commit()

    # Set cookies for browser clients completing 2FA flow
    _set_auth_cookies(response, result)

    return result


# ---------------------------------------------------------------------------
# POST /api/auth/forgot
# ---------------------------------------------------------------------------


@router.post(
    "/forgot",
    response_model=MessageResponse,
    summary="Request a password reset token",
    description=(
        "Generates a one-use reset token if the email exists. "
        "Always returns 200 — no user enumeration."
    ),
)
async def forgot(
    body: ForgotRequest,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Generate a password reset token (no email sent — C-03 scope)."""
    result = await auth_service.forgot(
        email=body.email,
        session=session,
    )
    await session.commit()
    return result


# ---------------------------------------------------------------------------
# POST /api/auth/reset
# ---------------------------------------------------------------------------


@router.post(
    "/reset",
    response_model=MessageResponse,
    summary="Reset password with a recovery token",
    description=(
        "Validates the reset token (not used, not expired), "
        "sets the new Argon2id password hash and marks the token as used."
    ),
)
async def reset(
    body: ResetRequest,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Consume a reset token and update the user's password."""
    result = await auth_service.reset(
        plain_token=body.token,
        new_password=body.new_password,
        session=session,
    )
    await session.commit()
    return result


# ---------------------------------------------------------------------------
# C-05: Impersonation endpoints
# IMPORTANT: /impersonar/finalizar MUST be declared BEFORE /impersonar/{target_id}
# so that FastAPI routes "finalizar" as a literal path, not as a UUID.
# ---------------------------------------------------------------------------


@router.post(
    "/impersonar/finalizar",
    response_model=TokenResponse,
    summary="Finalizar sesión de impersonación",
    description=(
        "Recibe el token de impersonación activo y retorna un nuevo access token "
        "limpio sin el claim impersonated_id. Registra IMPERSONACION_FINALIZAR "
        "en el audit log. Si no hay impersonación activa, retorna un token normal "
        "(operación no-op — no es un error)."
    ),
)
async def finalizar_impersonacion(
    request: Request,
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """End an impersonation session and return a clean access token.

    Reads the impersonated_id from the current JWT (if present), generates a
    new access token without that claim, and records the IMPERSONACION_FINALIZAR
    action in the audit log.

    If no impersonation is active, returns a clean token without any audit entry
    (no-op behavior as per spec).
    """
    from app.core.security import decode_token as _decode

    # Read impersonated_id from the current token (if any).
    # Token source: cookie first (browser clients), then Authorization: Bearer header.
    impersonado_id_for_audit: uuid.UUID | None = None
    raw_token_for_claims: str | None = request.cookies.get("access_token")
    if not raw_token_for_claims:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token_for_claims = auth_header[7:]

    if raw_token_for_claims:
        try:
            claims = _decode(raw_token_for_claims)
            impersonated_id_str = claims.get("impersonated_id")
            if impersonated_id_str:
                impersonado_id_for_audit = uuid.UUID(impersonated_id_str)
        except Exception:
            pass  # decode already failed in get_current_user; guard only

    # Generate a clean access token (no impersonated_id claim)
    clean_token = create_access_token(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        roles=[],  # roles populated via DB in require_permission; see C-04
        impersonated_id=None,
    )

    # Audit only if there was an active impersonation
    if impersonado_id_for_audit is not None:
        await audit(
            session,
            actor_id=current_user.id,
            tenant_id=current_user.tenant_id,
            accion="IMPERSONACION_FINALIZAR",
            detalle={"impersonado_id": str(impersonado_id_for_audit)},
            impersonado_id=impersonado_id_for_audit,
        )
        await session.commit()

    return TokenResponse(access_token=clean_token)


@router.post(
    "/impersonar/{target_id}",
    response_model=TokenResponse,
    summary="Iniciar sesión de impersonación",
    description=(
        "Permite a un usuario con permiso impersonacion:usar obtener un access token "
        "con claim impersonated_id apuntando al usuario destino del mismo tenant. "
        "Registra IMPERSONACION_INICIAR en el audit log. "
        "No emite refresh token nuevo — la sesión impersonada dura hasta que el "
        "access token expire (15 min) o se llame a /impersonar/finalizar."
    ),
)
async def iniciar_impersonacion(
    target_id: uuid.UUID,
    _: None = Depends(require_permission("impersonacion:usar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Start an impersonation session for the given target user.

    Validates:
      - target_id != actor.id (HTTP 422 — self-impersonation not allowed)
      - target_id belongs to an active user of the same tenant (HTTP 404 if not)

    Returns a new access token with impersonated_id claim + audit entry.
    No refresh token is emitted (D-04 from design.md).
    """
    # Self-impersonation guard
    if target_id == current_user.id:
        raise HTTPException(
            status_code=422,
            detail="No puedes impersonarte a ti mismo",
        )

    # Load target user — must belong to the same tenant (tenant-scoped lookup)
    from app.repositories.usuario_repo import UsuarioRepository

    repo = UsuarioRepository(session, current_user.tenant_id)
    target_user = await repo.get_by_id(target_id)

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuario destino no encontrado",
        )

    # Generate impersonation access token with impersonated_id claim
    impersonation_token = create_access_token(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        roles=[],  # roles populated via DB in require_permission; see C-04
        impersonated_id=target_id,
    )

    # Audit the impersonation start
    await audit(
        session,
        actor_id=current_user.id,
        tenant_id=current_user.tenant_id,
        accion="IMPERSONACION_INICIAR",
        detalle={"impersonado_id": str(target_id)},
        impersonado_id=target_id,
    )
    await session.commit()

    return TokenResponse(access_token=impersonation_token)
