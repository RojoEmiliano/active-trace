"""
app/main.py — FastAPI application bootstrap.

Creates and configures the FastAPI application:
  1. Configures structured JSON logging.
  2. Creates the async database engine (lifespan).
  3. Registers routers.
  4. Initialises OpenTelemetry instrumentation.
  5. Adds middleware (CORS placeholder, request logging).

Entry point for uvicorn:
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.database import dispose_engine, get_session_factory, init_engine
from app.core.logging import configure_logging
from app.core.observability import init_telemetry

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown events.

    Startup:
        - Initialise the async database engine.

    Shutdown:
        - Dispose the engine and release all pool connections.
    """
    settings = get_settings()
    logger.info("Starting activia-trace API", extra={"env": settings.app_env})

    init_engine(settings.database_url)
    logger.info("Database engine initialised")

    # Iniciar worker de comunicaciones (no-bloqueante)
    worker_task = None
    if settings.n8n_webhook_url:
        from workers.comunicaciones_worker import ComunicacionesWorker
        from workers.email_sender import N8NEmailSender
        sender = N8NEmailSender(settings.n8n_webhook_url)
        worker = ComunicacionesWorker(sender, settings.worker_interval_seconds)
        worker_task = asyncio.create_task(worker.start(get_session_factory()))
        logger.info("Worker de comunicaciones iniciado")

    yield

    if worker_task is not None:
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

    logger.info("Shutting down activia-trace API")
    await dispose_engine()
    logger.info("Database engine disposed")


def create_app() -> FastAPI:
    """Application factory — returns a fully configured FastAPI instance.

    Using a factory function (instead of a module-level `app`) makes it easy
    to create isolated instances in tests.
    """
    settings = get_settings()

    # 1. Configure logging first so all subsequent startup messages are structured.
    configure_logging(level=settings.log_level)

    # 2. Create the FastAPI application.
    application = FastAPI(
        title="activia-trace API",
        description=(
            "Gestión académica y trazabilidad multi-tenant. "
            "Capa de orquestación sobre Moodle."
        ),
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )

    # 3. Register routers.
    _register_routers(application)

    # 4. Register middleware.
    _register_middleware(application, settings)

    # 5. Initialise OpenTelemetry (non-fatal — logs warning and continues if it fails).
    init_telemetry(
        application,
        service_name=settings.otel_service_name,
        otlp_endpoint=settings.otlp_endpoint,
    )

    logger.info("activia-trace API configured", extra={"env": settings.app_env})
    return application


def _register_routers(application: FastAPI) -> None:
    """Register all API routers."""
    from app.api.v1.routers.health import router as health_router
    from app.api.v1.routers.auth import router as auth_router
    from app.api.v1.routers.rbac import router as rbac_router
    from app.api.v1.routers.admin.carreras import router as carreras_router
    from app.api.v1.routers.admin.cohortes import router as cohortes_router
    from app.api.v1.routers.admin.materias import router as materias_router
    from app.api.v1.routers.admin.usuarios import router as usuarios_router
    from app.api.v1.routers.asignaciones import router as asignaciones_router
    from app.api.v1.routers.equipos import router as equipos_router
    from app.api.v1.routers.padron import router as padron_router
    from app.api.v1.routers.calificaciones import router as calificaciones_router
    from app.api.v1.routers.umbral import router as umbral_router
    from app.api.v1.routers.analisis import router as analisis_router
    from app.api.v1.routers.monitores import router as monitores_router
    from app.api.v1.routers.comunicaciones import router as comunicaciones_router
    from app.api.v1.routers.encuentros import router as encuentros_router
    from app.api.v1.routers.guardias import router as guardias_router
    from app.api.v1.routers.coloquios import router as coloquios_router
    from app.api.v1.routers.avisos import router as avisos_router
    from app.api.v1.routers.tareas import router as tareas_router
    from app.api.v1.routers.programas import router as programas_router
    from app.api.v1.routers.fechas_academicas import router as fechas_academicas_router
    from app.api.v1.routers.auditoria import router as auditoria_router
    from app.api.v1.routers.perfil import router as perfil_router
    from app.api.v1.routers.inbox import router as inbox_router
    from app.api.v1.routers.liquidaciones import router as liquidaciones_router
    from app.api.v1.routers.facturas import router as facturas_router
    from app.api.v1.routers.alumnos import router as alumnos_router

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(rbac_router)
    application.include_router(carreras_router)
    application.include_router(cohortes_router)
    application.include_router(materias_router)
    application.include_router(usuarios_router)
    application.include_router(asignaciones_router)
    application.include_router(equipos_router)
    application.include_router(padron_router)
    application.include_router(calificaciones_router)
    application.include_router(umbral_router)
    application.include_router(analisis_router)
    application.include_router(monitores_router)
    application.include_router(comunicaciones_router)
    application.include_router(encuentros_router)
    application.include_router(guardias_router)
    application.include_router(coloquios_router)
    application.include_router(avisos_router)
    application.include_router(tareas_router)
    application.include_router(programas_router)
    application.include_router(fechas_academicas_router)
    application.include_router(auditoria_router)
    application.include_router(perfil_router)
    application.include_router(inbox_router)
    application.include_router(liquidaciones_router)
    application.include_router(facturas_router)
    application.include_router(alumnos_router)


def _register_middleware(application: FastAPI, settings: Settings) -> None:
    """Register application middleware."""
    from app.core.request_context import current_request_ip, current_request_ua

    @application.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        forwarded_for = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ip = forwarded_for or request.headers.get("x-real-ip") or (request.client.host if request.client else None)
        ua = request.headers.get("user-agent")
        current_request_ip.set(ip)
        current_request_ua.set(ua)
        return await call_next(request)

    # CORS — origins configured via ALLOWED_ORIGINS env variable.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# Module-level app instance — used by uvicorn and docker CMD.
# Tests use create_app() directly to get isolated instances.
app: FastAPI = create_app()
