"""
app/repositories/refresh_token_repo.py — Repository for JWT refresh token management (C-03).

Supports: create, lookup by jti, revoke single, revoke entire family (family invalidation).
All operations that inspect a jti must be cross-tenant (jti is a UUID, global unique PK).
Family invalidation also operates globally on family_root_jti.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usuario import RefreshToken


class RefreshTokenRepository:
    """Repository for RefreshToken persistence.

    Not inheriting BaseRepository because refresh_tokens have special lookup
    semantics (by jti — the PK) that don't fit the tenant-scoped default queries.
    The tenant_id is always explicitly validated by the service.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, token: RefreshToken) -> RefreshToken:
        """Persist a new RefreshToken.

        Args:
            token: The RefreshToken instance to persist.

        Returns:
            The same instance after flush.
        """
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_jti(self, jti: uuid.UUID) -> RefreshToken | None:
        """Retrieve a RefreshToken by its jti (global lookup — jti is PK).

        Args:
            jti: The JWT ID of the refresh token.

        Returns:
            The RefreshToken if found, None otherwise.
        """
        stmt = select(RefreshToken).where(RefreshToken.jti == jti)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def revoke(self, jti: uuid.UUID) -> bool:
        """Revoke a single refresh token by setting its revoked_at to now.

        Args:
            jti: The JWT ID of the refresh token to revoke.

        Returns:
            True if the token was found and revoked, False if not found.
        """
        token = await self.get_by_jti(jti)
        if token is None:
            return False
        token.revoked_at = datetime.now(UTC)
        self._session.add(token)
        await self._session.flush()
        return True

    async def revoke_family(self, family_root_jti: uuid.UUID) -> int:
        """Revoke ALL active tokens in a family (family invalidation).

        Called when a replay attack is detected (a revoked jti is presented again).
        Sets revoked_at on every token in the family where revoked_at IS NULL.

        Args:
            family_root_jti: The root jti of the family to invalidate.

        Returns:
            Number of tokens revoked.
        """
        now = datetime.now(UTC)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.family_root_jti == family_root_jti,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
            .execution_options(synchronize_session="fetch")
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        return result.rowcount  # type: ignore[return-value]
