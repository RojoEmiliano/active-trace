"""
app/services/perfil_service.py — Servicio de perfil propio del usuario (C-20).

Implementa:
  - get_perfil: retorna el Usuario autenticado (ya cargado del JWT)
  - update_perfil: actualiza los campos editables del usuario autenticado

Reglas de arquitectura:
  - tenant_id y user_id SIEMPRE desde el JWT (nunca del body)
  - cuil, dni y email son de solo lectura — no se pueden actualizar vía este servicio
  - Sin auditoría separada en C-20 (puede agregarse en change posterior)
  - Flujo: Router → Service → Repository → Model
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usuario import Usuario
from app.repositories.usuario_repo import UsuarioRepository
from app.schemas.perfil import PerfilUpdateRequest


class PerfilService:
    """Servicio para gestionar el perfil del usuario autenticado."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = UsuarioRepository(session, tenant_id)

    async def get_perfil(self, user_id: uuid.UUID) -> Usuario:
        """Retorna el usuario autenticado por su ID.

        Nunca retorna None — si el usuario no existe (situación anómala
        si llegó hasta aquí con JWT válido), lanza 404.
        """
        user = await self._repo.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Usuario no encontrado")
        return user

    async def update_perfil(
        self,
        user_id: uuid.UUID,
        datos: PerfilUpdateRequest,
    ) -> Usuario:
        """Actualiza los campos editables del perfil del usuario autenticado.

        Solo modifica campos con valores no-None en el payload.
        cuil, dni y email nunca se modifican aquí (D2 del design.md).
        """
        user = await self.get_perfil(user_id)

        update_data = datos.model_dump(exclude_none=True)

        # Aplicar solo los campos provistos (patch parcial)
        for campo, valor in update_data.items():
            setattr(user, campo, valor)

        self._session.add(user)
        return user
