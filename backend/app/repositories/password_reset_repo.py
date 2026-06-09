"""
app/repositories/password_reset_repo.py — Repository for PasswordResetToken (C-03).

Supports: create, lookup by token_hash (SHA-256), mark as used.
The lookup is by the SHA-256 hash of the plain token — never the plain token.
"""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usuario import PasswordResetToken


class PasswordResetRepository:
    """Repository for PasswordResetToken persistence."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, token: PasswordResetToken) -> PasswordResetToken:
        """Persist a new PasswordResetToken.

        Args:
            token: The PasswordResetToken instance to persist.

        Returns:
            The same instance after flush.
        """
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_token_hash(self, token_hash: str) -> PasswordResetToken | None:
        """Find a reset token by its SHA-256 hash.

        Args:
            token_hash: SHA-256 hex digest of the plain reset token.

        Returns:
            The PasswordResetToken if found, None otherwise.
        """
        stmt = select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_used(self, token: PasswordResetToken) -> PasswordResetToken:
        """Mark a reset token as used by setting used_at to now.

        Args:
            token: The PasswordResetToken to mark as used.

        Returns:
            The updated token instance.
        """
        token.used_at = datetime.now(UTC)
        self._session.add(token)
        await self._session.flush()
        return token
