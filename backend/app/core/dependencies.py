"""
core/dependencies.py — FastAPI dependency injection utilities.

Implemented in C-01:
  - get_db: async session per request

Implemented in C-03:
  - get_current_user: resolves identity + tenant from JWT Bearer token (fail-closed)

Implemented in C-04:
  - require_permission: RBAC guard factory — fail-closed (403 si sin permiso)

Updated in jwt-storage-y-csrf:
  - get_current_user: reads token from HttpOnly cookie first, falls back to
    Authorization: Bearer header for backward compatibility with API clients / tests.
"""
import uuid

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db  # noqa: F401 — re-exported for convenience
from app.core.security import decode_token

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_db),
):
    """Resolve the authenticated user from the JWT access token.

    Token source priority (fail-closed — 401 if neither present):
      1. HttpOnly cookie ``access_token`` (browser clients with Opción C cookies)
      2. Authorization: Bearer header (API clients, test suite, backward compat)

    After resolving the raw token string, verifies its signature and expiration,
    validates it is an access token (not refresh or mfa), then loads the
    corresponding Usuario from the database using the user_id and tenant_id
    from the verified JWT claims.

    Identity rule: the user_id and tenant_id are ALWAYS derived from the verified
    JWT payload — never from query params, body fields, or other request data.

    Returns:
        The authenticated and active Usuario instance.

    Raises:
        HTTPException(401): Token absent, invalid signature, expired, wrong type,
                            user not found, or user is soft-deleted.
    """
    # 1. Try cookie first (browser clients with HttpOnly cookies)
    raw_token: str | None = request.cookies.get("access_token")

    # 2. Fall back to Authorization: Bearer header (API clients / tests)
    if not raw_token and credentials is not None:
        raw_token = credentials.credentials

    if not raw_token:
        raise HTTPException(status_code=401, detail="Authorization header required")

    try:
        claims = decode_token(raw_token)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    # Validate this is an access token — not refresh or mfa
    if claims.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")

    try:
        user_id = uuid.UUID(claims["sub"])
        tenant_id = uuid.UUID(claims["tenant_id"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token claims")

    # Import here to avoid circular imports at module load time
    from app.repositories.usuario_repo import UsuarioRepository
    from app.models.usuario import UsuarioEstado

    repo = UsuarioRepository(session, tenant_id)
    # Use get_by_id (tenant-scoped) — user must belong to the token's tenant
    user = await repo.get_by_id(user_id)

    if user is None:
        raise HTTPException(status_code=401, detail="Token invalid or expired")

    # D-02: reject inactive users mid-session — generic message (no leak about deactivation)
    if user.estado != UsuarioEstado.activo:
        raise HTTPException(status_code=401, detail="Token invalid or expired")

    # D-03: save verified JWT claims to request.state so impersonation.py can read
    # impersonated_id without re-decoding the token (agnostic of Bearer vs cookie)
    request.state.jwt_claims = claims

    return user

