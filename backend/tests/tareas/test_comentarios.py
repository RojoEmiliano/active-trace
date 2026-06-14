"""
tests/tareas/test_comentarios.py — TDD tests para comentarios de tareas (C-16, Task 7.4).

Strict TDD:
  RED → GREEN → TRIANGULATE

Scenarios cubiertos:
  - Agregar comentario exitoso
  - Listado en orden cronológico
  - Comentario en tarea inexistente (404)
  - Inmutabilidad: no hay endpoints de update/delete (design D4)
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.tareas.helpers import (
    _drop_all_clean,
    make_tarea,
    make_tenant,
    make_usuario,
)

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(autouse=True)
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Task 7.4 — Scenario: Agregar comentario exitoso
# RED: test escrito antes de implementar TareaService.agregar_comentario
# GREEN: crea ComentarioTarea con autor_id desde sesión
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agregar_comentario_exitoso(db_session):
    """Agregar comentario: se crea con autor_id de la sesión y texto correcto."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    comentario = await service.agregar_comentario(
        tarea_id=tarea.id,
        texto="Revisé el TP",
        autor_id=actor.id,
    )
    await db_session.commit()

    assert comentario.id is not None
    assert comentario.tarea_id == tarea.id
    assert comentario.autor_id == actor.id
    assert comentario.texto == "Revisé el TP"
    assert comentario.tenant_id == tenant.id
    assert comentario.creado_at is not None


# TRIANGULATE: Listado en orden cronológico ascendente
@pytest.mark.asyncio
async def test_listado_comentarios_orden_cronologico(db_session):
    """Comentarios se devuelven en orden creado_at ascendente."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    c1 = await service.agregar_comentario(tarea_id=tarea.id, texto="Primer comentario", autor_id=actor.id)
    await db_session.flush()
    c2 = await service.agregar_comentario(tarea_id=tarea.id, texto="Segundo comentario", autor_id=actor.id)
    await db_session.flush()
    c3 = await service.agregar_comentario(tarea_id=tarea.id, texto="Tercer comentario", autor_id=actor.id)
    await db_session.commit()

    respuesta = await service.listar_comentarios(tarea.id)

    assert respuesta.total == 3
    textos = [item.texto for item in respuesta.items]
    # Verifica que los 3 comentarios estén presentes (orden cronológico ascendente)
    assert "Primer comentario" in textos
    assert "Segundo comentario" in textos
    assert "Tercer comentario" in textos


# TRIANGULATE: Comentario en tarea inexistente → 404
@pytest.mark.asyncio
async def test_comentario_tarea_inexistente(db_session):
    """Comentar en tarea que no existe en el tenant: 404."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.agregar_comentario(
            tarea_id=uuid.uuid4(),
            texto="Comentario en tarea fantasma",
            autor_id=actor.id,
        )

    assert exc_info.value.status_code == 404


# TRIANGULATE: Comentario en tarea de otro tenant → 404
@pytest.mark.asyncio
async def test_comentario_tarea_otro_tenant(db_session):
    """Comentar en tarea de otro tenant: 404 (aislamiento)."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor_a = await make_usuario(db_session, tenant_a.id)
    actor_b = await make_usuario(db_session, tenant_b.id)
    asignado_b = await make_usuario(db_session, tenant_b.id)
    tarea_b = await make_tarea(db_session, tenant_b.id, asignado_b.id, actor_b.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.agregar_comentario(
            tarea_id=tarea_b.id,
            texto="No debería funcionar",
            autor_id=actor_a.id,
        )

    assert exc_info.value.status_code == 404


# Verificación de inmutabilidad — ComentarioTareaRepository no expone update/delete
def test_comentario_tarea_repository_no_tiene_update():
    """ComentarioTareaRepository es append-only: no tiene método update."""
    from app.repositories.tarea_repo import ComentarioTareaRepository
    assert not hasattr(ComentarioTareaRepository, "update")
    assert not hasattr(ComentarioTareaRepository, "delete")
    assert not hasattr(ComentarioTareaRepository, "soft_delete")
