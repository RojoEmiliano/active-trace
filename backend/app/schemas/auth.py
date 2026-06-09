"""
app/schemas/auth.py — Pydantic v2 DTOs for authentication endpoints (C-03).

All schemas use extra='forbid' to reject undeclared fields (rule #5).
No PII or sensitive data appears in response schemas.
"""
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class _StrictModel(BaseModel):
    """Base with extra='forbid' for all auth DTOs."""
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class LoginRequest(_StrictModel):
    """POST /api/auth/login request body."""

    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=1, description="Plain-text password")


class RefreshRequest(_StrictModel):
    """POST /api/auth/refresh request body."""

    refresh_token: str = Field(..., description="The current refresh JWT")


class LogoutRequest(_StrictModel):
    """POST /api/auth/logout request body."""

    refresh_token: str = Field(..., description="The refresh JWT to revoke")


class Verify2FARequest(_StrictModel):
    """POST /api/auth/2fa/verify request body."""

    mfa_token: str = Field(..., description="The temporary MFA JWT from /login")
    totp_code: str = Field(..., min_length=6, max_length=6, description="6-digit TOTP code")


class ForgotRequest(_StrictModel):
    """POST /api/auth/forgot request body."""

    email: str = Field(..., description="Email address to send recovery to")


class ResetRequest(_StrictModel):
    """POST /api/auth/reset request body."""

    token: str = Field(..., description="The plain reset token received out-of-band")
    new_password: str = Field(..., min_length=8, description="The new plain-text password")


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class TokenPair(_StrictModel):
    """Access + refresh token pair returned on successful login or rotation."""

    access_token: str = Field(..., description="Short-lived JWT access token (15 min)")
    refresh_token: str = Field(..., description="Long-lived JWT refresh token")
    token_type: str = Field(default="bearer", description="Token type (always 'bearer')")


class MfaChallengeResponse(_StrictModel):
    """Response when login requires 2FA verification."""

    mfa_required: bool = Field(default=True)
    mfa_token: str = Field(..., description="Short-lived JWT to complete MFA (5 min)")


class Enroll2FAResponse(_StrictModel):
    """Response from POST /api/auth/2fa/enroll."""

    totp_secret: str = Field(..., description="Base32 TOTP secret (store securely)")
    provisioning_uri: str = Field(..., description="otpauth:// URI for QR code generation")


class MessageResponse(_StrictModel):
    """Generic success message response."""

    message: str = Field(..., description="Human-readable result message")


class MeResponse(_StrictModel):
    """Response from GET /api/v1/users/me — current user profile + permissions."""

    id: uuid.UUID = Field(..., description="User UUID")
    email: str = Field(..., description="User email address")
    nombre: str | None = Field(default=None, description="User display name")
    roles: list[str] = Field(default_factory=list, description="Assigned role names")
    permissions: list[str] = Field(
        default_factory=list,
        description="Effective permission codes (modulo:accion)",
    )
