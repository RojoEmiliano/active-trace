"""
app/core/audit.py — Helper `audit()` para registrar acciones en el audit log (C-05).

Design (D-02 from design.md):
  `audit()` is an explicit async function — NOT a decorator, NOT a context manager.
  Called directly from Services with keyword-only arguments.

  Rationale:
    - Visible and legible in the service code (not hidden behind a decorator).
    - Parameters are statically validated.
    - Easy to test: just call the function with a session and assert on the DB.

  Transaction semantics:
    - Does NOT commit — the caller controls the transaction.
    - Pattern: service calls `audit()` then the router calls `session.commit()`.
    - If the caller rolls back, the audit entry is also rolled back (correct behavior
      for failed operations — we don't want audit entries for uncommitted actions).

  Error handling (OQ-AUD-2, resolved as "fail loud"):
    - Propagates all exceptions — a DB failure during audit WILL block the action.
    - This is the conservative choice: an incomplete audit log is worse than a failed
      request. Can be revisited if it causes operational issues.

Usage (from a Service):
    from app.core.audit import audit

    async def my_service_method(session, user, ...):
        # ... business logic ...
        await audit(
            session,
            actor_id=user.id,
            tenant_id=user.tenant_id,
            accion="CALIFICACIONES_IMPORTAR",
            detalle={"archivo": "padron_2026.csv"},
            filas_afectadas=150,
        )
        # The router will call session.commit()
"""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.request_context import current_request_ip, current_request_ua
from app.repositories.audit_repo import AuditRepository


async def audit(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    tenant_id: uuid.UUID,
    accion: str,
    detalle: dict | None = None,
    filas_afectadas: int = 0,
    materia_id: uuid.UUID | None = None,
    impersonado_id: uuid.UUID | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Register an audit log entry for a significant system action.

    Adds the audit entry to the session without committing. The caller
    controls the transaction lifecycle — this function only does the insert.

    Args:
        session: The active async database session.
        actor_id: UUID of the real authenticated user (never the impersonated user).
        tenant_id: UUID of the tenant context for this action.
        accion: Standardized action code (e.g. "IMPERSONACION_INICIAR",
                "CALIFICACIONES_IMPORTAR"). Use SCREAMING_SNAKE_CASE constants.
        detalle: Optional structured context as a dict (stored as JSONB).
        filas_afectadas: Number of rows affected (default 0 for non-bulk actions).
        materia_id: Optional UUID of the associated course.
        impersonado_id: Optional UUID of the impersonated user (set when the
                        actor was performing actions as another user).
        ip: Optional client IP address (IPv4 or IPv6 notation, max 45 chars).
        user_agent: Optional HTTP User-Agent header value.

    Returns:
        None — the AuditLog instance is added to the session and will be
        persisted when the caller commits.

    Raises:
        sqlalchemy.exc.IntegrityError: If FK constraints are violated (e.g.,
            actor_id or tenant_id do not exist).
        Exception: Any other DB-level error — propagated without suppression
            (fail loud per OQ-AUD-2 resolution).
    """
    repo = AuditRepository(session)
    await repo.create(
        actor_id=actor_id,
        tenant_id=tenant_id,
        accion=accion,
        detalle=detalle,
        filas_afectadas=filas_afectadas,
        materia_id=materia_id,
        impersonado_id=impersonado_id,
        ip=ip if ip is not None else current_request_ip.get(),
        user_agent=user_agent if user_agent is not None else current_request_ua.get(),
    )
