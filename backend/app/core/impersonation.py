"""
app/core/impersonation.py — ImpersonationContext dataclass and FastAPI dependency (C-05).

Design (D-03 from design.md):
  `get_current_user` is NOT modified — it retains its original signature and behavior,
  returning the real authenticated user from the JWT `sub` claim.

  `get_impersonation_context` is a SEPARATE dependency used by endpoints that need
  awareness of impersonation (currently only the impersonation router itself).

  ImpersonationContext bundles:
    actor      — the real authenticated user (from JWT sub)
    impersonated — the impersonated user (from JWT impersonated_id claim), or None

  JWT claim layout for impersonation tokens:
    {
      "sub": "<actor_uuid>",          # always the real user
      "tenant_id": "<tenant_uuid>",
      "impersonated_id": "<target_uuid>",  # only present during impersonation
      "roles": [...],
      "exp": ...,
      "type": "access"
    }

  Security invariants:
    - The JWT signature was already verified by decode_token inside get_current_user.
    - get_impersonation_context calls get_current_user internally — no re-verification.
    - If impersonated_id is present but the user doesn't exist or belongs to a
      different tenant → HTTP 403 (fail closed, not 404, to avoid leaking existence).
    - Cross-tenant impersonation is EXPLICITLY blocked by the tenant scope check.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import decode_token
from app.models.usuario import Usuario

_bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# ImpersonationContext dataclass (D-03)
# ---------------------------------------------------------------------------


@dataclass
class ImpersonationContext:
    """Context bundle for endpoints that support impersonation.

    actor:        The real authenticated user — extracted from JWT `sub`.
                  This is always the user who actually authenticated.
    impersonated: The user being impersonated, if any — loaded from DB
                  using the `impersonated_id` claim from the JWT.
                  None if no impersonation is active.

    Use `is_impersonating` to check whether impersonation is active.
    Use `impersonado_id` to pass to the audit() helper.
    """

    actor: Usuario
    impersonated: Usuario | None = None

    @property
    def is_impersonating(self) -> bool:
        """True if the actor is currently impersonating another user."""
        return self.impersonated is not None

    @property
    def impersonado_id(self) -> uuid.UUID | None:
        """UUID of the impersonated user, or None if not impersonating."""
        return self.impersonated.id if self.impersonated else None


# ---------------------------------------------------------------------------
# FastAPI Dependency: get_impersonation_context (D-03)
# ---------------------------------------------------------------------------


async def get_impersonation_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ImpersonationContext:
    """Resolve the impersonation context from the Bearer JWT.

    Calls get_current_user internally (via Depends) to get the actor.
    Then reads the `impersonated_id` claim from the same JWT (no re-verification —
    the signature was already checked by decode_token inside get_current_user).

    If `impersonated_id` is present:
      - Loads the Usuario from DB (same session, scoped to actor's tenant).
      - If not found or belongs to a different tenant → HTTP 403.

    If `impersonated_id` is absent:
      - Returns ImpersonationContext(actor=current_user, impersonated=None).

    Args:
        credentials: The Bearer token from the Authorization header.
        current_user: The real authenticated user (from get_current_user).
        session: The async database session.

    Returns:
        ImpersonationContext with actor (always set) and impersonated (or None).

    Raises:
        HTTPException(401): Token absent or invalid (raised by get_current_user).
        HTTPException(403): impersonated_id present but user not found or wrong tenant.
    """
    # Extract impersonated_id from JWT claims (token already verified by get_current_user)
    impersonated_id_str: str | None = None

    if credentials is not None:
        try:
            claims = decode_token(credentials.credentials)
            impersonated_id_str = claims.get("impersonated_id")
        except Exception:
            # decode_token already raised in get_current_user; this is a safety guard
            pass

    if impersonated_id_str is None:
        # No impersonation active — return context with actor only
        return ImpersonationContext(actor=current_user, impersonated=None)

    # Parse and validate the impersonated_id UUID
    try:
        impersonated_uuid = uuid.UUID(impersonated_id_str)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=403,
            detail="Token de impersonación inválido: impersonated_id no es un UUID válido",
        )

    # Load the impersonated user — must belong to the SAME tenant as the actor
    from app.repositories.usuario_repo import UsuarioRepository

    repo = UsuarioRepository(session, current_user.tenant_id)
    impersonated = await repo.get_by_id(impersonated_uuid)

    if impersonated is None:
        # User not found or belongs to a different tenant → 403 (fail-closed)
        # We use 403 (not 404) to avoid leaking cross-tenant existence information
        raise HTTPException(
            status_code=403,
            detail="Usuario impersonado no encontrado o no pertenece al tenant",
        )

    return ImpersonationContext(actor=current_user, impersonated=impersonated)
