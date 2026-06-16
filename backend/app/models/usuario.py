"""
app/models/usuario.py — User model: auth + identity fields (C-03 + C-07).

Models:
  Usuario          — full user record: auth fields (C-03) + identity/PII fields (C-07)
  RefreshToken     — JWT refresh token persistence for rotation + family invalidation
  PasswordResetToken — one-use password recovery token (stored as SHA-256)

Security notes:
  - email is PII encrypted via EncryptedString (AES-256-GCM, non-deterministic)
  - email_lookup_hash is HMAC-SHA256(email.lower(), ENCRYPTION_KEY) — deterministic,
    unique, indexed; used for login lookups WITHOUT decrypting the full table
  - totp_secret, dni, cuil, cbu, alias_cbu are PII encrypted via EncryptedString
  - password_hash is Argon2id (already opaque; not additionally encrypted)
  - token_hash in PasswordResetToken is SHA-256 of the plain token (never stored plain)
  - All tables carry tenant_id (rule #9 — row-level multi-tenancy)
  - Soft delete only (rule #13 — audit append-only)
"""
from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import EncryptedString
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class UsuarioEstado(str, enum.Enum):
    """Estado de ciclo de vida de un Usuario.

    - activo: el usuario puede autenticarse y operar en el sistema.
    - inactivo: el usuario está deshabilitado; el login es rechazado.
    """

    activo = "activo"
    inactivo = "inactivo"


class Usuario(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """User record: auth credentials (C-03) + identity and PII fields (C-07).

    Auth fields: email (encrypted), email_lookup_hash (HMAC), password_hash (Argon2id),
    totp_secret (encrypted, nullable).

    Identity fields (C-07): nombre, apellidos, legajo, facturador, estado + PII
    (dni, cuil, cbu, alias_cbu) — all encrypted via EncryptedString TypeDecorator.
    """

    __tablename__ = "usuarios"
    __table_args__ = (
        # email_lookup_hash must be unique per tenant — same email in different tenants is allowed.
        # The composite (tenant_id, email_lookup_hash) enforces the correct multi-tenant uniqueness.
        # C-32: changed from global unique to per-tenant unique.
        UniqueConstraint("tenant_id", "email_lookup_hash", name="uq_usuarios_tenant_email_lookup_hash"),
    )

    # PII — stored as AES-256-GCM ciphertext via EncryptedString TypeDecorator
    email: Mapped[str] = mapped_column(
        EncryptedString,
        nullable=False,
        comment="Email address — stored as AES-256-GCM ciphertext (PII)",
    )

    # Deterministic HMAC-SHA256(email.lower(), ENCRYPTION_KEY) for O(1) login lookup.
    # Not reversible, contains no PII in usable form.
    email_lookup_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="HMAC-SHA256 of normalized email — used for login lookup without decrypting",
    )

    # Argon2id hash — already opaque, no additional encryption needed.
    password_hash: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Argon2id password hash (PHC format)",
    )

    # TOTP secret — PII encrypted. null = 2FA not active for this user.
    totp_secret: Mapped[str | None] = mapped_column(
        EncryptedString,
        nullable=True,
        default=None,
        comment="TOTP secret — stored as AES-256-GCM ciphertext; null = 2FA disabled",
    )

    # ------------------------------------------------------------------
    # C-07: Identity and profile fields
    # ------------------------------------------------------------------

    nombre: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None,
        comment="Nombre(s) del usuario",
    )
    apellidos: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None,
        comment="Apellido(s) del usuario",
    )
    banco: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None,
        comment="Entidad bancaria del usuario",
    )
    regional: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None,
        comment="Delegación o sede de pertenencia",
    )
    legajo: Mapped[str | None] = mapped_column(
        String(100), nullable=True, default=None,
        comment="Número de legajo institucional (atributo de negocio, no identidad)",
    )
    legajo_profesional: Mapped[str | None] = mapped_column(
        String(100), nullable=True, default=None,
        comment="Legajo en el colegio/registro profesional",
    )
    facturador: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false",
        comment="True si el usuario emite facturas propias (monotributo u otro)",
    )
    estado: Mapped[UsuarioEstado] = mapped_column(
        Enum(
            UsuarioEstado,
            name="usuario_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=UsuarioEstado.activo,
        server_default="activo",
        comment="Estado de ciclo de vida: Activo (puede operar) o Inactivo (inhabilitado)",
    )

    # ------------------------------------------------------------------
    # C-07: PII fields — all encrypted via EncryptedString TypeDecorator
    # ------------------------------------------------------------------

    dni: Mapped[str | None] = mapped_column(
        EncryptedString, nullable=True, default=None,
        comment="DNI — AES-256-GCM ciphertext (PII)",
    )
    cuil: Mapped[str | None] = mapped_column(
        EncryptedString, nullable=True, default=None,
        comment="CUIL — AES-256-GCM ciphertext (PII)",
    )
    cbu: Mapped[str | None] = mapped_column(
        EncryptedString, nullable=True, default=None,
        comment="CBU bancaria — AES-256-GCM ciphertext (PII)",
    )
    alias_cbu: Mapped[str | None] = mapped_column(
        EncryptedString, nullable=True, default=None,
        comment="Alias CBU — AES-256-GCM ciphertext (PII)",
    )


class RefreshToken(Base):
    """JWT refresh token persistence for rotation and family invalidation.

    Each login creates a new family (family_root_jti = jti).
    Each rotation: old jti is revoked, new jti is created with parent_jti = old.
    Replay detection: if a revoked jti is presented, ALL tokens with the same
    family_root_jti are revoked (family invalidation).
    """

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_tenant_id", "tenant_id"),
        Index("ix_refresh_tokens_family_root_jti", "family_root_jti"),
        Index("ix_refresh_tokens_user_id", "user_id"),
    )

    # jti is the PK — UUID v4, generated per token creation
    jti: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        comment="JWT ID — unique identifier for this refresh token",
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Owner of this refresh token",
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id"),
        nullable=False,
        comment="Tenant context — must match the user's tenant",
    )

    # Nullable — None for the first token in a family (created at login)
    parent_jti: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
        default=None,
        comment="jti of the token that was rotated to produce this one; null = root of family",
    )

    # Same for all tokens in a family (the jti of the first login token)
    family_root_jti: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        comment="Root jti of the rotation family — shared by all descendants",
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Token expiration timestamp",
    )

    # null = active; non-null = revoked (logout or rotation)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Revocation timestamp; null = still active",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
        comment="Creation timestamp",
    )


class PasswordResetToken(Base, UUIDPrimaryKeyMixin):
    """One-use password recovery token.

    Only the SHA-256 hash of the plain token is stored — never the plain token.
    The plain token is generated, sent (externally), and used once.
    """

    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        Index("ix_password_reset_tokens_tenant_id", "tenant_id"),
        Index("ix_password_reset_tokens_user_id", "user_id"),
        Index("ix_password_reset_tokens_token_hash", "token_hash"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="User requesting the password reset",
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id"),
        nullable=False,
        comment="Tenant context",
    )

    # SHA-256 hex digest of the plain token (64 hex chars). NEVER store plain token.
    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hex of the plain reset token — never store the plain token",
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Token expiration timestamp",
    )

    # null = not yet used; non-null = used (mark on successful reset)
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Timestamp when the token was consumed; null = still available",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
        comment="Creation timestamp",
    )
