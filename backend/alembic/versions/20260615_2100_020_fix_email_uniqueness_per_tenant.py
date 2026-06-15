"""020 — fix email uniqueness per tenant.

Replaces the global unique constraint on email_lookup_hash with a composite
constraint on (tenant_id, email_lookup_hash), allowing the same email address
to exist in multiple tenants independently.

C-32: fix-email-uniqueness-per-tenant
  - Bug: uq_usuarios_email_lookup_hash was GLOBAL, blocking cross-tenant users.
  - Fix: composite (tenant_id, email_lookup_hash) enforces uniqueness per tenant.

Revision ID: e0f1a2b3c4d5
Revises: d4e5f6a7b8c9
Create Date: 2026-06-15 21:00:00.000000+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "e0f1a2b3c4d5"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the global unique constraint on email_lookup_hash alone.
    # Using IF EXISTS for safety in case the constraint name differs in some environments.
    op.execute(
        "ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS uq_usuarios_email_lookup_hash"
    )

    # Create the per-tenant composite unique constraint.
    op.create_unique_constraint(
        "uq_usuarios_tenant_email_lookup_hash",
        "usuarios",
        ["tenant_id", "email_lookup_hash"],
    )


def downgrade() -> None:
    # Revert to the global unique constraint on email_lookup_hash.
    op.drop_constraint(
        "uq_usuarios_tenant_email_lookup_hash",
        "usuarios",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_usuarios_email_lookup_hash",
        "usuarios",
        ["email_lookup_hash"],
    )
