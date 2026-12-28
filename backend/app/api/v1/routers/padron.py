"""
app/api/v1/routers/padron.py — Endpoints del padrón de alumnos (C-09).

Endpoints:
  POST /api/v1/padron/cargar          → upload xlsx/csv (preview o confirmar)
  POST /api/v1/padron/vaciar          → vaciar padrón de una tripleta
  POST /api/v1/padron/sync-moodle     → sync on-demand con Moodle WS
  GET  /api/v1/padron/versiones       → historial de versiones
  GET  /api/v1/padron/preview         → entradas de la versión activa
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.padron import (
    EntradaPadronRead,
    PadronCargaPreview,
    PadronSyncMoodleInput,
    PadronVaciarInput,
    PadronVaciarResponse,
    VersionPadronRead,
)
from app.services.padron_service import PadronService

router = APIRouter(prefix="/api/v1/padron", tags=["padron"])


@router.post("/cargar")
async def cargar_padron(
    file: UploadFile,
    response: Response,
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    confirmar: bool = Query(default=False),
    _: None = Depends(require_permission("padron:cargar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PadronCargaPreview | VersionPadronRead:
    file_bytes = await file.read()
    filename = file.filename or "upload"
    service = PadronService(session, current_user.tenant_id)

    if not confirmar:
        try:
            preview = await service.preview(file_bytes, filename)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return PadronCargaPreview(**preview)

    version = await service.cargar(
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        file_bytes=file_bytes,
        filename=filename,
        actor_id=current_user.id,
    )
    await session.commit()
    await session.refresh(version)
    response.status_code = 201
    return VersionPadronRead.model_validate(version)


@router.post("/vaciar", response_model=PadronVaciarResponse)
async def vaciar_padron(
    body: PadronVaciarInput,
    _: None = Depends(require_permission("padron:cargar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PadronVaciarResponse:
    service = PadronService(session, current_user.tenant_id)
    vaciadas = await service.vaciar(
        materia_id=body.materia_id,
        cohorte_id=body.cohorte_id,
        actor_id=current_user.id,
    )
    await session.commit()
    return PadronVaciarResponse(vaciadas=vaciadas)


@router.post("/sync-moodle", response_model=VersionPadronRead, status_code=201)
async def sync_moodle(
    body: PadronSyncMoodleInput,
    _: None = Depends(require_permission("padron:cargar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> VersionPadronRead:
    service = PadronService(session, current_user.tenant_id)
    version = await service.sync_moodle(
        materia_id=body.materia_id,
        cohorte_id=body.cohorte_id,
        course_id=body.course_id,
        moodle_base_url=body.moodle_base_url,
        moodle_token=body.moodle_token,
        actor_id=current_user.id,
    )
    await session.commit()
    await session.refresh(version)
    return VersionPadronRead.model_validate(version)


@router.get("/versiones", response_model=list[VersionPadronRead])
async def listar_versiones(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("padron:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[VersionPadronRead]:
    service = PadronService(session, current_user.tenant_id)
    versiones = await service.historial(materia_id, cohorte_id)
    return [VersionPadronRead.model_validate(v) for v in versiones]


@router.get("/preview", response_model=list[EntradaPadronRead])
async def preview_activo(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("padron:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[EntradaPadronRead]:
    service = PadronService(session, current_user.tenant_id)
    from app.repositories.version_padron_repo import VersionPadronRepository
    from app.repositories.entrada_padron_repo import EntradaPadronRepository

    vp_repo = VersionPadronRepository(session, current_user.tenant_id)
    ep_repo = EntradaPadronRepository(session, current_user.tenant_id)

    activa = await vp_repo.get_activa(materia_id, cohorte_id)
    if activa is None:
        return []
    entradas = await ep_repo.list_by_version(activa.id)
    return [EntradaPadronRead.model_validate(e) for e in entradas]
