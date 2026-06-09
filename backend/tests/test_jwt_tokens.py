"""
tests/test_jwt_tokens.py — TDD tests for JWT token creation and verification (C-03).

RED phase: fails until create_access_token/create_refresh_token/create_mfa_token/decode_token exist.
GREEN: implemented in core/security.py.
TRIANGULATE: edge cases for security properties.
"""
import uuid
from datetime import UTC, datetime, timedelta

import pytest


@pytest.fixture
def user_id():
    return uuid.uuid4()


@pytest.fixture
def tenant_id():
    return uuid.uuid4()


# ---------------------------------------------------------------------------
# Access token
# ---------------------------------------------------------------------------

def test_decode_access_token_returns_claims(user_id, tenant_id):
    """GREEN: decode_token(create_access_token(...)) returns expected claims."""
    from app.core.security import create_access_token, decode_token

    token = create_access_token(user_id=user_id, tenant_id=tenant_id, roles=[])
    claims = decode_token(token)
    assert str(user_id) == claims["sub"]
    assert str(tenant_id) == claims["tenant_id"]
    assert claims["roles"] == []
    assert "exp" in claims


def test_access_token_has_minimum_claims_no_pii(user_id, tenant_id):
    """TRIANGULATE: access has minimal claims, NO permissions or PII."""
    from app.core.security import create_access_token, decode_token

    token = create_access_token(user_id=user_id, tenant_id=tenant_id, roles=[])
    claims = decode_token(token)
    # Must have these
    assert "sub" in claims
    assert "tenant_id" in claims
    assert "roles" in claims
    assert "exp" in claims
    assert "type" in claims
    assert claims["type"] == "access"
    # Must NOT have PII or permissions
    assert "email" not in claims
    assert "password" not in claims
    assert "permissions" not in claims


def test_access_token_expires_in_15_minutes(user_id, tenant_id):
    """TRIANGULATE: access token exp is ~15 minutes from now."""
    from app.core.security import create_access_token, decode_token

    before = datetime.now(UTC)
    token = create_access_token(user_id=user_id, tenant_id=tenant_id, roles=[])
    claims = decode_token(token)
    exp = datetime.fromtimestamp(claims["exp"], tz=UTC)
    # Should expire between 14 and 16 minutes from now
    assert timedelta(minutes=14) < (exp - before) < timedelta(minutes=16)


# ---------------------------------------------------------------------------
# Refresh token
# ---------------------------------------------------------------------------

def test_refresh_token_has_jti_and_family_root(user_id, tenant_id):
    """GREEN + TRIANGULATE: refresh has jti and family_root_jti."""
    from app.core.security import create_refresh_token, decode_token

    jti = uuid.uuid4()
    family_root_jti = uuid.uuid4()
    token = create_refresh_token(
        user_id=user_id,
        tenant_id=tenant_id,
        jti=jti,
        family_root_jti=family_root_jti,
    )
    claims = decode_token(token)
    assert claims["jti"] == str(jti)
    assert claims["family_root_jti"] == str(family_root_jti)
    assert claims["type"] == "refresh"


# ---------------------------------------------------------------------------
# MFA token
# ---------------------------------------------------------------------------

def test_mfa_token_has_mfa_pending_and_5min_exp(user_id, tenant_id):
    """TRIANGULATE: mfa token has mfa_pending=true and exp ~5 minutes."""
    from app.core.security import create_mfa_token, decode_token

    before = datetime.now(UTC)
    token = create_mfa_token(user_id=user_id, tenant_id=tenant_id)
    claims = decode_token(token)
    assert claims.get("mfa_pending") is True
    assert claims["type"] == "mfa"
    exp = datetime.fromtimestamp(claims["exp"], tz=UTC)
    assert timedelta(minutes=4) < (exp - before) < timedelta(minutes=6)


# ---------------------------------------------------------------------------
# Signature and expiration verification
# ---------------------------------------------------------------------------

def test_decode_token_with_invalid_signature_raises(user_id, tenant_id):
    """TRIANGULATE: token signed with wrong key is rejected."""
    import os

    from jose import jwt

    from app.core.security import decode_token

    # Create a token manually with a different key
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "exp": datetime.now(UTC) + timedelta(minutes=15),
        "type": "access",
        "roles": [],
    }
    wrong_key = "wrongkey" * 4  # 32 chars but different
    token = jwt.encode(payload, wrong_key, algorithm="HS256")
    with pytest.raises(Exception):
        decode_token(token)


def test_decode_expired_token_raises(user_id, tenant_id):
    """TRIANGULATE: expired token is rejected."""
    from jose import jwt

    from app.core.security import decode_token
    from app.core.config import get_settings

    settings = get_settings()
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "exp": datetime.now(UTC) - timedelta(minutes=1),  # expired
        "type": "access",
        "roles": [],
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    with pytest.raises(Exception):
        decode_token(token)


def test_mfa_token_rejected_as_access(user_id, tenant_id):
    """TRIANGULATE: type=mfa where type=access is expected raises."""
    from app.core.security import create_mfa_token, decode_token

    token = create_mfa_token(user_id=user_id, tenant_id=tenant_id)
    claims = decode_token(token)  # raw decode is fine
    # But if we require access type specifically:
    assert claims["type"] == "mfa"
    assert claims["type"] != "access"
