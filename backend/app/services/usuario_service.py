"""app/services/usuario_service.py — Servicio ABM de Usuario (C-07)."""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.security import compute_email_lookup_hash, hash_password
from app.models.usuario import Usuario, UsuarioEstado
from app.repositories.usuario_repo import UsuarioRepository
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate


class UsuarioService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = UsuarioRepository(session, tenant_id)

    async def crear(self, body: UsuarioCreate, actor_id: uuid.UUID) -> Usuario:
        email_hash = compute_email_lookup_hash(body.email)
        existente = await self._repo.get_by_email_hash(email_hash)
        if existente is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Ya existe un usuario con ese email en este tenant",
            )

        usuario = Usuario(
            email=body.email,
            email_lookup_hash=email_hash,
            password_hash=hash_password(body.password),
            nombre=body.nombre,
            apellidos=body.apellidos,
            banco=body.banco,
            regional=body.regional,
            legajo=body.legajo,
            legajo_profesional=body.legajo_profesional,
            facturador=body.facturador,
            dni=body.dni,
            cuil=body.cuil,
            cbu=body.cbu,
            alias_cbu=body.alias_cbu,
        )
        await self._repo.add(usuario)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="USUARIO_CREAR",
            detalle={"nombre": body.nombre, "apellidos": body.apellidos},
        )
        return usuario

    async def obtener(self, usuario_id: uuid.UUID) -> Usuario:
        u = await self._repo.get_by_id(usuario_id)
        if u is None:
            raise HTTPException(status_code=404, detail="Usuario no encontrado")
        return u

    async def listar(self, estado: UsuarioEstado | None = None, search: str | None = None) -> list[Usuario]:
        return await self._repo.list_by_estado(estado, search)

    async def actualizar(
        self, usuario_id: uuid.UUID, body: UsuarioUpdate, actor_id: uuid.UUID
    ) -> Usuario:
        usuario = await self.obtener(usuario_id)
        cambios = body.model_dump(exclude_none=True)
        await self._repo.update(usuario, cambios)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="USUARIO_MODIFICAR",
            detalle={"usuario_id": str(usuario_id), **{
                k: v for k, v in cambios.items()
                if k not in ("dni", "cuil", "cbu", "alias_cbu")
            }},
        )
        return usuario
