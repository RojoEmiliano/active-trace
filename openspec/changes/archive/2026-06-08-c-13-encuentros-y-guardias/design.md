## Context

El sistema ya cuenta con la capa de infraestructura completa (C-01 a C-04): FastAPI async, SQLAlchemy 2.0 async, Alembic, auditoría, RBAC, multi-tenancy row-level y worker de comunicaciones. El módulo de encuentros y guardias se incorpora como un dominio nuevo sobre esa base, sin modificar la estructura existente.

El flujo FL-06 describe el ciclo de vida completo: el PROFESOR crea una serie recurrente → el sistema materializa todas las instancias → cada instancia se actualiza post-encuentro → se genera el bloque HTML → COORDINADOR supervisa globalmente. Las guardias son un registro independiente de disponibilidad de atención.

Constraints heredados:
- `tenant_id` obligatorio en cada tabla; repositories filtran por tenant por defecto.
- Identidad siempre desde JWT verificado; permisos declarados con `require_permission`.
- Soft delete en lugar de hard delete.
- Flujo unidireccional Router → Service → Repository → Model.
- ≤500 LOC por archivo; una migración por cambio de schema.

## Goals / Non-Goals

**Goals:**

- Modelar `SlotEncuentro`, `InstanciaEncuentro` y `Guardia` con sus relaciones y ciclo de vida completos.
- Generar automáticamente instancias semanales a partir de un slot (`cant_semanas > 0`).
- Soportar encuentro único (`cant_semanas = 0`, `fecha_unica` no nula).
- Edición parcial de instancias (estado, meet_url, video_url, comentario).
- Endpoint de generación del bloque HTML con encuentros y grabaciones.
- Vista de administración global de encuentros para COORDINADOR/ADMIN.
- CRUD de guardias con consulta y exportación CSV.
- Cobertura de tests ≥80% líneas, ≥90% reglas de negocio.

**Non-Goals:**

- Reserva de turnos por alumno (eso es coloquios, C-10/C-11).
- Envío automático de avisos o emails al crear un encuentro (puede ser futuro).
- Integración real-time con servicios de videoconferencia (meet_url es solo un campo de texto).
- UI frontend (este change es solo backend).

## Decisions

### D1 — Generación síncrona de instancias

**Decisión**: La generación de todas las instancias de un slot recurrente ocurre en la misma transacción del `POST /api/encuentros/slots`. No se usa el worker asíncrono.

**Alternativa descartada**: worker asíncrono (como en comunicaciones). Se descarta porque la cantidad máxima de instancias (cant_semanas, típicamente ≤30) es acotada y la generación síncrona simplifica el flujo, evita estados intermedios y hace el endpoint determinístico.

**Trade-off aceptado**: si alguien crea un slot con `cant_semanas` muy grande (ej. 52) habrá un insert masivo en la misma request. Se mitiga validando `cant_semanas ∈ [1, 52]` en el schema Pydantic.

### D2 — Separación SlotEncuentro / InstanciaEncuentro

**Decisión**: Mantener la separación de la KB (E9/E10). `SlotEncuentro` es la plantilla; `InstanciaEncuentro` es el encuentro concreto editable. Un encuentro único crea un slot con `cant_semanas = 0` y `fecha_unica` no nula, y genera exactamente una instancia.

**Alternativa descartada**: unificar en una sola tabla con campo `es_recurrente`. La separación permite que la coordinación supervise instancias individuales sin acoplar la lógica de recurrencia a cada registro.

### D3 — Generación del bloque HTML

**Decisión**: La generación es un endpoint GET (`/api/encuentros/html`) que devuelve un string HTML con el listado de encuentros de una materia/asignación. La generación es lado-servidor, sin template engine externo: se construye con f-strings en Python.

**Alternativa descartada**: retornar JSON y delegar la renderización al frontend. Se descarta porque la especificación F6.4 dice "fragmento listo para publicar en el aula virtual" — el docente lo copia directamente.

### D4 — Exportación de guardias

**Decisión**: El endpoint `GET /api/guardias/export` devuelve `text/csv` con `Content-Disposition: attachment`. La generación usa el módulo `csv` de stdlib Python (sin dependencias adicionales).

**Alternativa descartada**: exportación a Excel. CSV es suficiente para el caso de uso y no agrega dependencias pesadas.

### D5 — Permisos RBAC

| Permiso | Roles | Endpoints |
|---------|-------|-----------|
| `encuentros:gestionar` | PROFESOR, COORDINADOR | POST slots, PUT instancias, GET html |
| `encuentros:ver` | COORDINADOR, ADMIN | GET admin |
| `guardias:registrar` | TUTOR | POST guardias |
| `guardias:ver` | COORDINADOR, ADMIN | GET guardias, GET guardias/export |

PROFESOR solo puede ver y editar sus propios slots e instancias (scope por `asignacion_id`). COORDINADOR/ADMIN ven todo el tenant.

### D6 — Estructura de módulos

```
app/
  encuentros/
    router.py        # endpoints /api/encuentros/*
    service.py       # lógica de negocio (generación, HTML)
    repository.py    # queries SQLAlchemy
    models.py        # SlotEncuentro, InstanciaEncuentro
    schemas.py       # Pydantic request/response
  guardias/
    router.py        # endpoints /api/guardias/*
    service.py
    repository.py
    models.py        # Guardia
    schemas.py
migrations/
  versions/0NN_slot_encuentro_instancia_encuentro_guardia.py
tests/
  encuentros/
    test_service.py  # lógica de negocio
    test_router.py   # integración con DB
  guardias/
    test_service.py
    test_router.py
```

## Risks / Trade-offs

- **[Riesgo] Integridad de tenant_id en FKs cruzadas**: `SlotEncuentro.asignacion_id` referencia una `Asignacion` que ya tiene `tenant_id`. Si el repository no valida que la asignación pertenece al tenant del token, se podría acceder a datos de otro tenant. → **Mitigación**: el repository valida que `asignacion.tenant_id == current_tenant_id` en todo acceso.

- **[Riesgo] Soft delete y listados**: si se listan instancias sin filtrar `deleted_at IS NULL`, aparecerán registros borrados. → **Mitigación**: el base repository del proyecto ya aplica el filtro; verificar que los nuevos repositories lo heredan.

- **[Trade-off] HTML generado sin sanitización**: el campo `titulo` y `comentario` provienen de usuarios autenticados, no de alumnos externos. Se considera riesgo bajo para el caso de uso (el HTML se publica en el LMS del propio tenant). Si en el futuro se expone a terceros, se deberá agregar escape HTML.

- **[Riesgo] cant_semanas sin límite superior puede generar inserts masivos**: → **Mitigación**: validar `1 ≤ cant_semanas ≤ 52` en Pydantic schema (D1).

## Migration Plan

1. Generar migración Alembic con `alembic revision --autogenerate -m "slot_encuentro_instancia_encuentro_guardia"`.
2. Revisar la migración generada antes de aplicar (verificar índices, FKs, defaults).
3. Aplicar con `alembic upgrade head` en entorno de staging; verificar que no hay datos previos afectados (tabla nueva).
4. Rollback: `alembic downgrade -1` (drop tables — seguro porque son tablas nuevas sin dependencias de otras migraciones).

## Open Questions

- _(ninguna bloqueante — el scope del change está completamente definido por la KB y el flujo FL-06)_
