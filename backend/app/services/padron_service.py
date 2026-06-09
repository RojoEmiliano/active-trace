"""
app/services/padron_service.py — Operaciones de alto nivel sobre el padrón de alumnos (C-09).

Operaciones:
  - preview: parsea archivo sin persistir, retorna stats + muestra
  - cargar: parse + versionado + persistencia + audit PADRON_CARGAR
  - vaciar: soft-delete entradas + desactivar versiones + audit PADRON_VACIAR
  - sync_moodle: sync from Moodle WS + llama cargar + audit PADRON_SYNC_MOODLE
  - historial: lista versiones de una tripleta, ordenado por cargado_at DESC
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.security import compute_email_lookup_hash, EncryptedString
from app.integrations.moodle_ws import MoodleWSClient
from app.models.entrada_padron import EntradaPadron
from app.models.version_padron import VersionPadron
from app.repositories.entrada_padron_repo import EntradaPadronRepository
from app.repositories.usuario_repo import UsuarioRepository
from app.repositories.version_padron_repo import VersionPadronRepository
from app.services.padron_parser import parse_padron_file


class PadronService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._vp_repo = VersionPadronRepository(session, tenant_id)
        self._ep_repo = EntradaPadronRepository(session, tenant_id)
        self._usuario_repo = UsuarioRepository(session, tenant_id)

    # ------------------------------------------------------------------ #
    # Preview (sin persistir)
    # ------------------------------------------------------------------ #

    async def preview(self, file_bytes: bytes, filename: str) -> dict:
        filas, warnings = parse_padron_file(file_bytes, filename)
        return {
            "filas": len(filas),
            "warnings": warnings,
            "preview": filas[:10],
        }

    # ------------------------------------------------------------------ #
    # Cargar padrón
    # ------------------------------------------------------------------ #

    async def cargar(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        file_bytes: bytes,
        filename: str,
        actor_id: uuid.UUID,
    ) -> VersionPadron:
        filas, _ = parse_padron_file(file_bytes, filename)

        # Desactivar versión activa anterior (si existe)
        await self._vp_repo.desactivar_activa(materia_id, cohorte_id)

        # Crear nueva VersionPadron
        version = VersionPadron(
            tenant_id=self._tenant_id,
            materia_id=materia_id,
            cohorte_id=cohorte_id,
            cargado_por=actor_id,
            cargado_at=datetime.now(timezone.utc),
            activa=True,
        )
        await self._vp_repo.save(version)

        # Crear EntradaPadron para cada fila
        entradas = await self._build_entradas(filas, version.id)
        await self._ep_repo.save_all(entradas)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="PADRON_CARGAR",
            detalle={
                "version_id": str(version.id),
                "materia_id": str(materia_id),
                "cohorte_id": str(cohorte_id),
                "count": len(entradas),
            },
        )
        return version

    # ------------------------------------------------------------------ #
    # Vaciar datos de materia (F1.5)
    # ------------------------------------------------------------------ #

    async def vaciar(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> int:
        vaciadas = await self._ep_repo.vaciar_tripleta(materia_id, cohorte_id)
        await self._vp_repo.desactivar_activa(materia_id, cohorte_id)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="PADRON_VACIAR",
            detalle={
                "materia_id": str(materia_id),
                "cohorte_id": str(cohorte_id),
                "vaciadas": vaciadas,
            },
        )
        return vaciadas

    # ------------------------------------------------------------------ #
    # Sync on-demand con Moodle WS
    # ------------------------------------------------------------------ #

    async def sync_moodle(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        course_id: int,
        moodle_base_url: str,
        moodle_token: str,
        actor_id: uuid.UUID,
    ) -> VersionPadron:
        client = MoodleWSClient(moodle_base_url, moodle_token)
        usuarios_moodle = await client.get_enrolled_users(course_id)

        # Convertir respuesta Moodle a formato interno del parser
        filas = _moodle_users_to_filas(usuarios_moodle)
        if not filas:
            raise HTTPException(
                status_code=404,
                detail="No se encontraron alumnos inscriptos en Moodle para este curso",
            )

        # Desactivar versión activa anterior
        await self._vp_repo.desactivar_activa(materia_id, cohorte_id)

        version = VersionPadron(
            tenant_id=self._tenant_id,
            materia_id=materia_id,
            cohorte_id=cohorte_id,
            cargado_por=actor_id,
            cargado_at=datetime.now(timezone.utc),
            activa=True,
        )
        await self._vp_repo.save(version)

        entradas = await self._build_entradas(filas, version.id)
        await self._ep_repo.save_all(entradas)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="PADRON_SYNC_MOODLE",
            detalle={
                "version_id": str(version.id),
                "materia_id": str(materia_id),
                "cohorte_id": str(cohorte_id),
                "course_id": course_id,
                "count": len(entradas),
            },
        )
        return version

    # ------------------------------------------------------------------ #
    # Historial de versiones
    # ------------------------------------------------------------------ #

    async def historial(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[VersionPadron]:
        return await self._vp_repo.list_by_tripleta(materia_id, cohorte_id)

    # ------------------------------------------------------------------ #
    # Helper privado: construir EntradaPadron desde filas parseadas
    # ------------------------------------------------------------------ #

    async def _build_entradas(
        self, filas: list[dict], version_id: uuid.UUID
    ) -> list[EntradaPadron]:
        entradas: list[EntradaPadron] = []
        for fila in filas:
            email_norm = fila["email"].lower().strip()
            lookup_hash = compute_email_lookup_hash(email_norm)

            # Intentar linkear con usuario existente del tenant
            usuario = await self._usuario_repo.get_by_email_hash(lookup_hash)

            entradas.append(
                EntradaPadron(
                    tenant_id=self._tenant_id,
                    version_id=version_id,
                    usuario_id=usuario.id if usuario else None,
                    nombre=fila.get("nombre", ""),
                    apellidos=fila.get("apellidos", ""),
                    email=email_norm,
                    email_lookup_hash=lookup_hash,
                    comision=fila.get("comision") or None,
                )
            )
        return entradas


def _moodle_users_to_filas(usuarios: list[dict]) -> list[dict]:
    """Convierte la respuesta de core_enrol_get_enrolled_users al formato interno."""
    filas: list[dict] = []
    for u in usuarios:
        email = (u.get("email") or "").strip().lower()
        if not email:
            continue
        first = u.get("firstname") or u.get("first_name") or ""
        last = u.get("lastname") or u.get("last_name") or ""
        filas.append({
            "nombre": first.strip(),
            "apellidos": last.strip(),
            "email": email,
            "comision": None,
        })
    return filas
