"""
core/security.py — Security utilities for activia-trace.

C-02 scope: AES-256 GCM PII encryption utilities.
  - encrypt_pii(plaintext, key) -> ciphertext (base64)
  - decrypt_pii(ciphertext, key) -> plaintext
  - EncryptedString: SQLAlchemy TypeDecorator for declarative PII columns

C-03 scope (implemented here):
  - hash_password(plain) -> str         — Argon2id via argon2-cffi
  - verify_password(plain, hashed) -> bool
  - create_access_token(user_id, tenant_id, roles) -> str
  - create_refresh_token(user_id, tenant_id, jti, family_root_jti, parent_jti) -> str
  - create_mfa_token(user_id, tenant_id) -> str
  - decode_token(token) -> dict         — verifies signature + expiration
  - generate_totp_secret() -> str
  - verify_totp(secret, code, valid_window) -> bool
  - totp_provisioning_uri(secret, email, issuer) -> str
  - compute_email_lookup_hash(email) -> str   — HMAC-SHA256 deterministic lookup hash

Design:
  AES-256 GCM: non-deterministic, nonce=96-bit random, format base64(nonce||ct||tag)
  Argon2id: argon2-cffi PasswordHasher with default parameters
  JWT: python-jose, HS256, SECRET_KEY; claims include type discriminator
  TOTP: pyotp, RFC 6238, tolerance window ±1 step

Security invariants:
  - Never logs plaintext, ciphertext, passwords or secrets
  - Identity always from verified token claims, never from request data
"""
import base64
import hmac
import os
import uuid
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import ExpiredSignatureError, JWTError, jwt
import pyotp
from sqlalchemy import String
from sqlalchemy.types import TypeDecorator

# Argon2id hasher — module-level singleton (thread-safe, reusable)
_ph = PasswordHasher()

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_NONCE_SIZE = 12  # 96 bits — standard GCM nonce size


# ---------------------------------------------------------------------------
# Internal key validation
# ---------------------------------------------------------------------------

def _validate_and_encode_key(key: str) -> bytes:
    """Validate that key produces exactly 32 bytes and return encoded bytes.

    AES-256 requires a 32-byte key. Since Settings.encryption_key is validated
    to exactly 32 ASCII characters, encoding to UTF-8 yields exactly 32 bytes.
    Raises ValueError for keys that do not produce 32 bytes.
    """
    key_bytes = key.encode("utf-8")
    if len(key_bytes) != 32:
        raise ValueError(
            f"encryption_key must encode to exactly 32 bytes for AES-256, "
            f"got {len(key_bytes)} bytes."
        )
    return key_bytes


# ---------------------------------------------------------------------------
# PII encryption helpers
# ---------------------------------------------------------------------------

def encrypt_pii(plaintext: str, encryption_key: str) -> str:
    """Encrypt a PII plaintext string using AES-256 GCM.

    Args:
        plaintext: The sensitive value to encrypt (e.g. DNI, CBU, email).
        encryption_key: A 32-character ASCII string from Settings.encryption_key.

    Returns:
        A base64-encoded string in the format: base64(nonce[12] || ciphertext || tag[16]).
        The result is safe to store in a TEXT/VARCHAR column.

    Raises:
        ValueError: If encryption_key does not encode to exactly 32 bytes.

    Security notes:
        - A fresh random 96-bit nonce is generated for every call (non-deterministic).
        - The GCM tag provides authenticated encryption — any tamper is detected on decrypt.
        - This function NEVER logs the plaintext or the resulting ciphertext.
    """
    key_bytes = _validate_and_encode_key(encryption_key)
    aesgcm = AESGCM(key_bytes)
    nonce = os.urandom(_NONCE_SIZE)
    # AESGCM.encrypt returns ciphertext || tag (tag is appended automatically)
    ciphertext_with_tag = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    # Store as base64(nonce || ciphertext || tag)
    payload = nonce + ciphertext_with_tag
    return base64.b64encode(payload).decode("ascii")


def decrypt_pii(ciphertext: str, encryption_key: str) -> str:
    """Decrypt a PII ciphertext produced by encrypt_pii.

    Args:
        ciphertext: A base64-encoded string in the format base64(nonce || ciphertext || tag).
        encryption_key: A 32-character ASCII string from Settings.encryption_key.

    Returns:
        The original plaintext string.

    Raises:
        ValueError: If encryption_key does not encode to exactly 32 bytes.
        InvalidTag: If the ciphertext has been tampered with (GCM integrity failure).
        Exception: If the ciphertext is malformed (invalid base64, truncated payload, etc.).

    Security notes:
        - This function NEVER logs the ciphertext or the recovered plaintext.
        - A tampered or truncated ciphertext raises an error rather than returning garbage.
    """
    key_bytes = _validate_and_encode_key(encryption_key)
    aesgcm = AESGCM(key_bytes)
    payload = base64.b64decode(ciphertext)
    nonce = payload[:_NONCE_SIZE]
    ciphertext_with_tag = payload[_NONCE_SIZE:]
    # AESGCM.decrypt raises InvalidTag if GCM authentication fails
    plaintext_bytes = aesgcm.decrypt(nonce, ciphertext_with_tag, None)
    return plaintext_bytes.decode("utf-8")


# ---------------------------------------------------------------------------
# SQLAlchemy TypeDecorator for declarative PII columns (D4 — optional utility)
# ---------------------------------------------------------------------------

def _get_encryption_key_from_settings() -> str:
    """Lazily load the encryption key from Settings.

    Called at ORM bind/result time (not at import time) so Settings can be
    loaded with the correct environment before any column is accessed.
    """
    from app.core.config import get_settings  # local import to avoid circular deps
    return get_settings().encryption_key


class EncryptedString(TypeDecorator):
    """SQLAlchemy column type that transparently encrypts on write and decrypts on read.

    Usage in a model:
        class MyModel(Base, UUIDPrimaryKeyMixin, ...):
            __tablename__ = "my_table"
            sensitive_field: Mapped[str | None] = mapped_column(EncryptedString)

    - Stored in the database as a ciphertext string (TEXT column).
    - Retrieved through the ORM as the original plaintext string.
    - Uses the same AES-256 GCM helper (encrypt_pii / decrypt_pii).
    - The column type in Python is str; in the DB it is a variable-length string.

    Security notes:
        - NULL values pass through unchanged (nullable PII columns are supported).
        - The TypeDecorator never logs plaintext or ciphertext.
    """

    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        """Encrypt the Python-side value before binding it to a SQL parameter."""
        if value is None:
            return None
        key = _get_encryption_key_from_settings()
        return encrypt_pii(value, key)

    def process_result_value(self, value: str | None, dialect) -> str | None:
        """Decrypt the database-side value when loading a result row."""
        if value is None:
            return None
        key = _get_encryption_key_from_settings()
        return decrypt_pii(value, key)


# ---------------------------------------------------------------------------
# C-03: Argon2id password hashing
# ---------------------------------------------------------------------------


def hash_password(plain: str) -> str:
    """Hash a plain-text password with Argon2id.

    Returns a string in Argon2id PHC format: $argon2id$v=...
    Never logs the plain-text password or the resulting hash.

    Args:
        plain: The plain-text password to hash.

    Returns:
        An Argon2id PHC-format hash string.
    """
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain-text password against an Argon2id hash.

    Returns True if the password matches, False otherwise.
    Never raises on mismatch — always returns bool.

    Args:
        plain: The plain-text password provided by the user.
        hashed: The stored Argon2id hash.

    Returns:
        True if the password matches, False otherwise.
    """
    try:
        return _ph.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


# ---------------------------------------------------------------------------
# C-03: JWT token creation and verification
# ---------------------------------------------------------------------------

_ALGORITHM = "HS256"


def _get_secret_key() -> str:
    """Lazily load the JWT secret key from Settings."""
    from app.core.config import get_settings
    return get_settings().secret_key


def create_access_token(
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    roles: list[str],
    expires_delta: timedelta | None = None,
    impersonated_id: uuid.UUID | None = None,
) -> str:
    """Create a signed JWT access token.

    Claims: sub (user_id), tenant_id, roles, exp, type=access.
    Optionally includes impersonated_id for impersonation sessions (C-05).
    Never includes permissions or PII.

    Args:
        user_id: The authenticated user's UUID.
        tenant_id: The tenant UUID (from the verified user record).
        roles: List of role strings (placeholder until C-04).
        expires_delta: Optional custom expiration; defaults to 15 minutes.
        impersonated_id: Optional UUID of the user being impersonated (C-05).
                         When set, the token carries an impersonated_id claim.
                         sub always remains the real authenticated user.

    Returns:
        A signed JWT string.
    """
    from app.core.config import get_settings
    settings = get_settings()
    delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "roles": roles,
        "exp": now + delta,
        "iat": now,
        "type": "access",
    }
    if impersonated_id is not None:
        payload["impersonated_id"] = str(impersonated_id)
    return jwt.encode(payload, _get_secret_key(), algorithm=_ALGORITHM)


def create_refresh_token(
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    jti: uuid.UUID,
    family_root_jti: uuid.UUID,
    parent_jti: uuid.UUID | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT refresh token.

    Claims: sub, tenant_id, jti, family_root_jti, parent_jti, exp, type=refresh.
    The jti is used for DB-backed revocation and rotation.

    Args:
        user_id: The authenticated user's UUID.
        tenant_id: The tenant UUID.
        jti: Unique identifier for this refresh token.
        family_root_jti: Root of the refresh token family (same for all rotations).
        parent_jti: The jti being replaced (None for initial login).
        expires_delta: Optional custom expiration; defaults to 30 days.

    Returns:
        A signed JWT string.
    """
    from app.core.config import get_settings
    settings = get_settings()
    delta = expires_delta or timedelta(days=settings.refresh_token_expire_days)
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "jti": str(jti),
        "family_root_jti": str(family_root_jti),
        "parent_jti": str(parent_jti) if parent_jti else None,
        "exp": now + delta,
        "iat": now,
        "type": "refresh",
    }
    return jwt.encode(payload, _get_secret_key(), algorithm=_ALGORITHM)


def create_mfa_token(
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived JWT token for the MFA gate.

    Claims: sub, tenant_id, mfa_pending=True, exp (~5 min), type=mfa.
    This token does NOT grant access to protected resources.

    Args:
        user_id: The user who passed password verification.
        tenant_id: The tenant UUID.
        expires_delta: Optional custom expiration; defaults to 5 minutes.

    Returns:
        A signed JWT string.
    """
    from app.core.config import get_settings
    settings = get_settings()
    delta = expires_delta or timedelta(minutes=settings.mfa_token_expire_minutes)
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "mfa_pending": True,
        "exp": now + delta,
        "iat": now,
        "type": "mfa",
    }
    return jwt.encode(payload, _get_secret_key(), algorithm=_ALGORITHM)


def decode_token(token: str) -> dict:
    """Verify and decode a JWT token.

    Verifies the signature and expiration. Returns the claims dict.
    Raises JWTError (or subclass) on failure — callers convert to HTTP errors.

    Args:
        token: The JWT string to verify.

    Returns:
        The decoded claims dict.

    Raises:
        jose.ExpiredSignatureError: Token has expired.
        jose.JWTError: Token has invalid signature or is malformed.
    """
    return jwt.decode(token, _get_secret_key(), algorithms=[_ALGORITHM])


# ---------------------------------------------------------------------------
# C-03: TOTP helpers (2FA)
# ---------------------------------------------------------------------------


def generate_totp_secret() -> str:
    """Generate a new random base32-encoded TOTP secret.

    Returns:
        A 32-character base32 string suitable for use with pyotp.
    """
    return pyotp.random_base32()


def verify_totp(secret: str, code: str, valid_window: int = 1) -> bool:
    """Verify a TOTP code against a secret with clock tolerance.

    Args:
        secret: The base32 TOTP secret.
        code: The 6-digit code provided by the user.
        valid_window: Number of steps to allow on each side (default ±1 step = ±30s).

    Returns:
        True if the code is valid within the window, False otherwise.
    """
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=valid_window)


def totp_provisioning_uri(secret: str, email: str, issuer: str = "activia-trace") -> str:
    """Generate a provisioning URI for a TOTP authenticator app.

    Args:
        secret: The base32 TOTP secret.
        email: The user's email address (used as account name in the URI).
        issuer: The service name shown in the authenticator app.

    Returns:
        An otpauth:// URI string suitable for QR code generation.
    """
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=email, issuer_name=issuer)


# ---------------------------------------------------------------------------
# C-03: Email lookup hash (HMAC-SHA256 deterministic)
# ---------------------------------------------------------------------------


def compute_email_lookup_hash(email: str) -> str:
    """Compute a deterministic HMAC-SHA256 hash for email lookup.

    The hash is computed over the lowercase-normalized email using the
    ENCRYPTION_KEY as the HMAC key. This allows O(1) lookup without
    storing the email in plaintext or performing full-table decryption.

    The hash is NOT reversible and contains no PII.

    Args:
        email: The raw email address (normalized to lowercase before hashing).

    Returns:
        A hex-encoded HMAC-SHA256 digest (64 hex chars).
    """
    from app.core.config import get_settings
    key = get_settings().encryption_key.encode("utf-8")
    normalized = email.lower().strip()
    return hmac.new(key, normalized.encode("utf-8"), sha256).hexdigest()
