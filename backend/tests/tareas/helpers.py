"""
tests/tareas/helpers.py — Helpers compartidos para los tests del módulo de tareas.

Patrón _drop_all_clean tomado de test_comunicacion_service.py.
"""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession


# ---------------------------------------------------------------------------
# Limpieza de DB (patrón establecido en el proyecto)
# ---------------------------------------------------------------------------

async def _drop_all_clean(conn) -> None:
    from app.core.database import Base
    import app.models  # noqa: F401
    from sqlalchemy import text

    await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
    result = await conn.execute(
        text(
            "SELECT typname FROM pg_type "
            "WHERE typcategory = 'E' "
            "AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')"
        )
    )
    for (typname,) in result.fetchall():
        await conn.execute(text(f'DROP TYPE IF EXISTS "{typname}" CASCADE'))


# ---------------------------------------------------------------------------
# Helpers de datos de prueba
# ---------------------------------------------------------------------------

async def make_tenant(session: AsyncSession):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"tarea-{uuid.uuid4().hex[:8]}",
        nombre="Test Tareas",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def make_usuario(session: AsyncSession, tenant_id: uuid.UUID):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"user-{uuid.uuid4().hex[:8]}@tarea.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P@ss!"),
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def make_materia(session: AsyncSession, tenant_id: uuid.UUID):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre=f"Materia {uuid.uuid4().hex[:4]}",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def make_tarea(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    asignado_a: uuid.UUID,
    asignado_por: uuid.UUID,
    titulo: str = "Tarea de prueba",
    descripcion: str | None = "Descripcion de prueba",
    materia_id: uuid.UUID | None = None,
):
    from app.tareas.models import EstadoTarea, Tarea
    t = Tarea(
        tenant_id=tenant_id,
        titulo=titulo,
        descripcion=descripcion,
        asignado_a=asignado_a,
        asignado_por=asignado_por,
        estado=EstadoTarea.pendiente,
        materia_id=materia_id,
    )
    session.add(t)
    await session.flush()
    return t
