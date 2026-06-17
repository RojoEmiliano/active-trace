"""
app/api/v1/routers/admin/usuarios.py — Endpoints ABM de Usuario (C-07).

Endpoints:
  POST   /api/v1/admin/usuarios/     → crear usuario (201)
  GET    /api/v1/admin/usuarios/     → listar usuarios (200)
  GET    /api/v1/admin/usuarios/{id} → obtener usuario (200)
  PATCH  /api/v1/admin/usuarios/{id} → actualizar parcial (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_any_permission, require_permission
from app.models.usuario import Usuario, UsuarioEstado
from app.schemas.usuario import UsuarioCreate, UsuarioRead, UsuarioUpdate
from app.services.usuario_service import UsuarioService

router = APIRouter(prefix="/api/v1/admin/usuarios", tags=["admin-usuarios"])


@router.post("/", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
async def crear_usuario(
    body: UsuarioCreate,
    _: None = Depends(require_permission("usuarios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    service = UsuarioService(session, current_user.tenant_id)
    usuario = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(usuario)
    return UsuarioRead.model_validate(usuario)


@router.get("/", response_model=list[UsuarioRead], status_code=status.HTTP_200_OK)
async def listar_usuarios(
    estado: UsuarioEstado | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    _: None = Depends(require_any_permission("usuarios:gestionar", "facturas:gestionar", "liquidaciones:operar", "equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[UsuarioRead]:
    service = UsuarioService(session, current_user.tenant_id)
    usuarios = await service.listar(estado=estado, search=search)
    return [UsuarioRead.model_validate(u) for u in usuarios]


@router.get("/{usuario_id}", response_model=UsuarioRead, status_code=status.HTTP_200_OK)
async def obtener_usuario(
    usuario_id: uuid.UUID,
    _: None = Depends(require_permission("usuarios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    service = UsuarioService(session, current_user.tenant_id)
    usuario = await service.obtener(usuario_id)
    return UsuarioRead.model_validate(usuario)


@router.patch("/{usuario_id}", response_model=UsuarioRead, status_code=status.HTTP_200_OK)
async def actualizar_usuario(
    usuario_id: uuid.UUID,
    body: UsuarioUpdate,
    _: None = Depends(require_permission("usuarios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UsuarioRead:
    service = UsuarioService(session, current_user.tenant_id)
    usuario = await service.actualizar(usuario_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(usuario)
    return UsuarioRead.model_validate(usuario)
