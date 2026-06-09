"""
app/schemas/impersonacion.py — Pydantic v2 DTOs for impersonation endpoints (C-05).

Endpoints:
  POST /api/auth/impersonar/{target_id}  — returns TokenResponse (access token only)
  POST /api/auth/impersonar/finalizar    — returns TokenResponse (clean access token)

Design (D-04 from design.md):
  - No refresh token is emitted for impersonation sessions.
  - The response shape is a single access token (unlike TokenPair which includes refresh).
  - No request body schemas needed: input is only a path parameter (target_id: UUID).

All schemas use extra='forbid' (project rule #5 — reject undeclared fields).
"""
from pydantic import BaseModel, ConfigDict, Field


class _StrictModel(BaseModel):
    """Base with extra='forbid' for all impersonacion DTOs."""

    model_config = ConfigDict(extra="forbid")


class TokenResponse(_StrictModel):
    """Single access token response for impersonation endpoints.

    Used by:
      - POST /api/auth/impersonar/{target_id}  — contains impersonated_id claim
      - POST /api/auth/impersonar/finalizar    — clean token without impersonated_id

    Note: Unlike TokenPair, no refresh_token is included — impersonation sessions
    do not receive a new refresh token (D-04 from design.md).
    """

    access_token: str = Field(..., description="Short-lived JWT access token (15 min)")
    token_type: str = Field(default="bearer", description="Token type (always 'bearer')")
