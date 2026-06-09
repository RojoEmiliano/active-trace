"""
core/observability.py — OpenTelemetry initialisation for the FastAPI application.

Instruments FastAPI so that every HTTP request generates a span.
The OTLP exporter is optional: if OTLP_ENDPOINT is empty or unset, traces are
produced but not exported (no-op exporter). The application starts normally
whether or not a telemetry backend is reachable.

Call init_telemetry(app, settings) once during application startup (lifespan).
"""
import logging

from fastapi import FastAPI

logger = logging.getLogger(__name__)


def init_telemetry(app: FastAPI, *, service_name: str, otlp_endpoint: str = "") -> None:
    """Initialise OpenTelemetry instrumentation for a FastAPI application.

    Args:
        app:          The FastAPI application instance.
        service_name: Service name tag added to all spans (e.g. "activia-trace-api").
        otlp_endpoint: OTLP exporter endpoint URL. If empty, a no-op exporter is used
                       and traces are not sent anywhere (but spans are still created
                       internally — useful for local development / testing).

    The function is intentionally non-fatal: any OTel initialisation error is
    logged as a warning and the application continues without telemetry.
    """
    try:
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)

        if otlp_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                    OTLPSpanExporter,
                )

                exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
                provider.add_span_processor(BatchSpanProcessor(exporter))
                logger.info(
                    "OpenTelemetry OTLP exporter configured",
                    extra={"otlp_endpoint": otlp_endpoint},
                )
            except Exception as exc:
                logger.warning(
                    "Failed to configure OTLP exporter — falling back to no-op",
                    extra={"error": str(exc), "otlp_endpoint": otlp_endpoint},
                )
        else:
            logger.info(
                "OpenTelemetry configured without exporter (no-op — OTLP_ENDPOINT not set)"
            )

        trace.set_tracer_provider(provider)

        # Instrument FastAPI — wraps request handling with span creation
        FastAPIInstrumentor.instrument_app(app)

        logger.info(
            "OpenTelemetry instrumentation active",
            extra={"service_name": service_name},
        )

    except ImportError as exc:
        logger.warning(
            "OpenTelemetry packages not available — telemetry disabled",
            extra={"error": str(exc)},
        )
    except Exception as exc:
        logger.warning(
            "OpenTelemetry initialisation failed — telemetry disabled",
            extra={"error": str(exc)},
        )
