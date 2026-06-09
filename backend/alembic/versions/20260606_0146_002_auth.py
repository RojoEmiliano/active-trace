"""002_auth — Create auth tables (C-03): usuarios, refresh_tokens, password_reset_tokens

Creates:
  - usuarios: minimal auth record (email encrypted, password_hash Argon2id, totp_secret encrypted nullable)
  - refresh_tokens: JWT refresh persistence with rotation and family invalidation support
  - password_reset_tokens: one-use recovery token (stored as SHA-256 hash)

All tables carry tenant_id (row-level multi-tenancy, rule #9).
down_revision: 001_tenant (a76a23442025)

Revision ID: 17f61069e867
Revises: a76a23442025
Create Date: 2026-06-06 01:46:56.888167+00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '17f61069e867'
down_revision: Union[str, None] = 'a76a23442025'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- usuarios ---
    op.create_table(
        'usuarios',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'email',
            sa.String(),
            nullable=False,
            comment='Email address — stored as AES-256-GCM ciphertext (PII)',
        ),
        sa.Column(
            'email_lookup_hash',
            sa.String(length=64),
            nullable=False,
            comment='HMAC-SHA256 of normalized email — used for login lookup without decrypting',
        ),
        sa.Column(
            'password_hash',
            sa.String(length=500),
            nullable=False,
            comment='Argon2id password hash (PHC format)',
        ),
        sa.Column(
            'totp_secret',
            sa.String(),
            nullable=True,
            comment='TOTP secret — stored as AES-256-GCM ciphertext; null = 2FA disabled',
        ),
        sa.Column('tenant_id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email_lookup_hash', name='uq_usuarios_email_lookup_hash'),
    )
    op.create_index('ix_usuarios_email_lookup_hash', 'usuarios', ['email_lookup_hash'], unique=False)
    op.create_index('ix_usuarios_tenant_id', 'usuarios', ['tenant_id'], unique=False)

    # --- password_reset_tokens ---
    op.create_table(
        'password_reset_tokens',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False, comment='User requesting the password reset'),
        sa.Column('tenant_id', sa.Uuid(), nullable=False, comment='Tenant context'),
        sa.Column(
            'token_hash',
            sa.String(length=64),
            nullable=False,
            comment='SHA-256 hex of the plain reset token — never store the plain token',
        ),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, comment='Token expiration timestamp'),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True, comment='Timestamp when the token was consumed; null = still available'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, comment='Creation timestamp'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['user_id'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_password_reset_tokens_tenant_id', 'password_reset_tokens', ['tenant_id'], unique=False)
    op.create_index('ix_password_reset_tokens_token_hash', 'password_reset_tokens', ['token_hash'], unique=False)
    op.create_index('ix_password_reset_tokens_user_id', 'password_reset_tokens', ['user_id'], unique=False)

    # --- refresh_tokens ---
    op.create_table(
        'refresh_tokens',
        sa.Column('jti', sa.Uuid(), nullable=False, comment='JWT ID — unique identifier for this refresh token'),
        sa.Column('user_id', sa.Uuid(), nullable=False, comment='Owner of this refresh token'),
        sa.Column('tenant_id', sa.Uuid(), nullable=False, comment="Tenant context — must match the user's tenant"),
        sa.Column('parent_jti', sa.Uuid(), nullable=True, comment='jti of the token that was rotated to produce this one; null = root of family'),
        sa.Column('family_root_jti', sa.Uuid(), nullable=False, comment='Root jti of the rotation family — shared by all descendants'),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, comment='Token expiration timestamp'),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True, comment='Revocation timestamp; null = still active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, comment='Creation timestamp'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['user_id'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('jti'),
    )
    op.create_index('ix_refresh_tokens_family_root_jti', 'refresh_tokens', ['family_root_jti'], unique=False)
    op.create_index('ix_refresh_tokens_tenant_id', 'refresh_tokens', ['tenant_id'], unique=False)
    op.create_index('ix_refresh_tokens_user_id', 'refresh_tokens', ['user_id'], unique=False)


def downgrade() -> None:
    # Drop in reverse FK order
    op.drop_index('ix_refresh_tokens_user_id', table_name='refresh_tokens')
    op.drop_index('ix_refresh_tokens_tenant_id', table_name='refresh_tokens')
    op.drop_index('ix_refresh_tokens_family_root_jti', table_name='refresh_tokens')
    op.drop_table('refresh_tokens')

    op.drop_index('ix_password_reset_tokens_user_id', table_name='password_reset_tokens')
    op.drop_index('ix_password_reset_tokens_token_hash', table_name='password_reset_tokens')
    op.drop_index('ix_password_reset_tokens_tenant_id', table_name='password_reset_tokens')
    op.drop_table('password_reset_tokens')

    op.drop_index('ix_usuarios_tenant_id', table_name='usuarios')
    op.drop_index('ix_usuarios_email_lookup_hash', table_name='usuarios')
    op.drop_table('usuarios')
