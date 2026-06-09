## Context

C-07 creó `Asignacion` con CRUD básico en `/api/v1/asignaciones`. C-08 agrega operaciones de alto nivel que el COORDINADOR necesita al inicio de cada cuatrimestre (FL-03). Estas operaciones son críticas por su naturaleza de escritura masiva: un error en `clonar` o `masiva` puede crear asignaciones incorrectas que otorguen permisos no deseados, de ahí el Governance ALTO.

No hay modelos nuevos — todo opera sobre `Asignacion`, `Usuario`, `Rol`, `Materia`, `Carrera`, `Cohorte`.

## Goals / Non-Goals

**Goals**:
- Exponer las operaciones F4.2–F4.7 con correcta atomicidad y auditoría
- Reusar `AsignacionRepository` + `UsuarioRepository` + repos de estructura académica (C-06)
- Export CSV en streaming (sin cargar todo en memoria para tenants grandes)

**Non-Goals**:
- No se crea un nuevo permiso — `equipos:asignar` de C-07 es suficiente
- No se introduce lógica de "equipo" como entidad DB — el equipo es una tripleta de filtro
- No se implementa UI (eso es C-23)

## Decisions

### D1 — Router `/api/v1/equipos` separado del CRUD `/api/v1/asignaciones`
Las operaciones de C-08 son semánticamente distintas al CRUD individual: operan sobre *grupos* de asignaciones, no sobre una sola. Un router dedicado `/api/v1/equipos` comunica mejor la intención y evita contaminar el router de C-07 con acciones masivas.

### D2 — `EquipoService` orquesta sobre `AsignacionRepository`
El servicio inyecta `AsignacionRepository`, `UsuarioRepository`, `CarreraRepository`, `CohorteRepository`, `MateriaRepository`. Todas las operaciones masivas ocurren en una única sesión SQLAlchemy (sin commits intermedios) para garantizar atomicidad completa. El router hace `await session.commit()` solo si el servicio no lanza excepción.

### D3 — `clonar`: filtra solo asignaciones `vigentes` de origen
Solo se duplican asignaciones cuyo `hasta IS NULL OR hasta >= hoy` en origen. Las asignaciones vencidas no se clonan — si el equipo del período anterior tenía docentes reemplazados, sus asignaciones ya estarán vencidas y no contaminan el nuevo período.

### D4 — `masiva`: un único loop + `session.add_all`
Se validan todos los `usuario_id[]` antes de insertar (query `IN`). Si alguno no existe en el tenant, `HTTPException(404)` aborta antes de cualquier insert. Tras validación, se construyen N objetos `Asignacion` y se pasan juntos a `session.add_all(asignaciones)` seguido de un único `flush`. El audit incluye la lista de IDs creados.

### D5 — `vigencia`: UPDATE en bulk via SQLAlchemy Core UPDATE
Para actualizar N filas sin cargarlas todas en memoria se usa `session.execute(update(Asignacion).where(...).values(...))`. Retorna `rowcount` directamente. El audit incluye `{"actualizadas": rowcount}`.

### D6 — Export CSV: `StreamingResponse` con generador
El endpoint de export usa `fastapi.responses.StreamingResponse` con un generador Python que itera los resultados por chunks (yield una fila por vez). Esto evita acumular el CSV completo en RAM para equipos con miles de asignaciones.

### D7 — `mis-asignaciones` no requiere permiso adicional
El endpoint lee solo las asignaciones del `current_user.id` → no expone datos de otros → no necesita `equipos:asignar`. Usar `get_current_user` como único guard es suficiente y no viola el principio fail-closed (el usuario solo ve sus datos).

### D8 — Sin nuevo permiso
`equipos:asignar` ya fue seeded en C-07 para ADMIN + COORDINADOR. No hay permiso nuevo. Si en el futuro se necesita granularidad (ej. `equipos:exportar`), es un change separado.

### D9 — Audit: sin PII en detalle
Los campos `usuario_email`, `nombre`, `apellidos` no deben aparecer en `audit_log.detalle`. El detalle solo incluye IDs y counts.

## Schema de inputs/outputs clave

```python
# POST /api/v1/equipos/masiva
class EquipoAsignacionMasivaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=50)
    rol_id: uuid.UUID
    materia_id: uuid.UUID | None = None
    carrera_id: uuid.UUID | None = None
    cohorte_id: uuid.UUID | None = None
    comisiones: list[str] = []
    desde: date
    hasta: date | None = None
    responsable_id: uuid.UUID | None = None

# POST /api/v1/equipos/clonar
class EquipoClonarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    materia_id_origen: uuid.UUID
    carrera_id_origen: uuid.UUID
    cohorte_id_origen: uuid.UUID
    materia_id_destino: uuid.UUID
    carrera_id_destino: uuid.UUID
    cohorte_id_destino: uuid.UUID
    desde_nuevo: date
    hasta_nuevo: date | None = None

# PATCH /api/v1/equipos/vigencia
class EquipoVigenciaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    materia_id: uuid.UUID
    carrera_id: uuid.UUID
    cohorte_id: uuid.UUID
    desde: date | None = None
    hasta: date | None = None
```

## Migration

Ninguna — no hay cambios de schema. `Asignacion` ya existe desde C-07.
