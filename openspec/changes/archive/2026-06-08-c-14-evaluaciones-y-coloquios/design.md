## Context

El módulo de coloquios implementa el flujo FL-07 de la KB: creación de convocatorias de evaluación oral, importación de alumnos habilitados, reserva de turnos con cupo y registro de resultados finales. Depende de C-07 (usuarios, asignaciones y RBAC ya operativos) y del stack base de C-01: FastAPI async, SQLAlchemy 2.0 async, Alembic, PostgreSQL, Pydantic v2. Las tablas `materia`, `cohorte`, `usuario` ya existen.

La migración llega como la novena del proyecto (`009`). No hay datos previos que migrar; es schema-only. El módulo no tiene dependencia de la cola de comunicaciones (C-08) ni de liquidaciones (C-18).

## Goals / Non-Goals

**Goals:**
- Tres tablas nuevas: `evaluacion`, `reserva_evaluacion`, `resultado_evaluacion` con full multi-tenancy y soft delete.
- API REST `/api/coloquios/*` separada por rol: COORDINADOR/ADMIN gestionan; ALUMNO reserva.
- Control de cupo atómico para reservas concurrentes (sin race condition).
- Métricas calculadas on-the-fly (sin campos desnormalizados de contadores).
- Cobertura de tests ≥80% líneas / ≥90% reglas de negocio.

**Non-Goals:**
- Interfaz frontend (C-22/23/24 scope).
- Notificaciones automáticas al alumno por email al reservar (F3.2 scope).
- Integraciones con Moodle para coloquios.
- Coloquios de tipo Parcial, TP o Recuperatorio (otros tipos de `Evaluacion` son posibles en futuro; este change implementa solo `Coloquio`).

## Decisions

### D1 — Modelo de cupos: campo en `Evaluacion` vs tabla de turnos independientes

**Alternativas:**
- A) Campos `dias_disponibles` y `cupos_por_dia` en `Evaluacion` (cupos lógicos, no filas físicas).
- B) Tabla `TurnoColoquio` con una fila por (día, cupo), con FK a `Evaluacion`.

**Decisión: A** — La KB (E14) define `dias_disponibles` como campo escalar de `Evaluacion`. Los cupos libres se calculan como `dias_disponibles * cupos_por_dia - COUNT(reservas_activas)`. Esto es suficiente para el flujo FL-07 y evita complejidad de esquema innecesaria. Si en el futuro se necesita asignar días específicos a alumnos, se agrega `fecha_hora` en `ReservaEvaluacion` (el campo ya existe en E14).

**Riesgo:** si el producto evoluciona a asignación de horario específico por turno, se requerirá ampliar el modelo. Aceptable para el MVP.

### D2 — Atomicidad en reserva de cupos: SELECT FOR UPDATE vs optimistic locking

**Alternativas:**
- A) `SELECT FOR UPDATE` sobre `Evaluacion` antes de insertar la reserva (pessimistic lock).
- B) Optimistic locking con campo `version` en `Evaluacion` y retry en capa de servicio.

**Decisión: A** — `SELECT FOR UPDATE` es directamente soportado por SQLAlchemy 2.0 async (`with_for_update()`). El lock dura microsegundos (solo el tiempo de la transacción de reserva). El volumen de concurrencia esperado (alumnos reservando) es bajo; el lock pesimista es más simple y predecible que el retry optimista para este dominio.

**Implementación:** `EvaluacionRepository.get_for_update(id)` usa `select(...).with_for_update()` dentro de la misma transacción que crea `ReservaEvaluacion`.

### D3 — Cálculo de cupos libres: en DB vs en capa de servicio

**Decisión:** el cálculo `cupos_libres = dias_disponibles * cupos_por_dia - COUNT(reservas_activas)` se ejecuta en una sola query SQL con `func.count()` y un left join. No se almacena como campo en `Evaluacion` para evitar desincronización con el estado real de reservas. El endpoint de listado incluye este cálculo en la proyección.

### D4 — Importación de alumnos: relación many-to-many vs tabla asociativa

**Alternativas:**
- A) Tabla asociativa `evaluacion_alumno` (many-to-many explícito).
- B) Columna JSONB en `Evaluacion` con array de `alumno_id`.

**Decisión: A** — Tabla `evaluacion_alumno` con `(evaluacion_id, alumno_id)` UNIQUE. Permite FK real hacia `usuario` y queries eficientes para verificar habilitación del alumno en tiempo de reserva. JSONB no permite FK ni índices eficientes sobre elementos.

**Nota:** esta tabla asociativa no es una de las tres tablas del scope principal (E14), pero es necesaria para implementar F7.2. Se crea en la misma migración `009`.

### D5 — Estructura de módulos

```
backend/app/
  models/
    evaluacion.py        # Evaluacion, ReservaEvaluacion, ResultadoEvaluacion, EvaluacionAlumno
  repositories/
    evaluacion_repo.py   # EvaluacionRepository (incluye get_for_update)
    reserva_repo.py      # ReservaRepository
    resultado_repo.py    # ResultadoRepository
  services/
    coloquio_service.py  # ColoquioService (lógica de negocio: cupos, habilitación, cancela)
  schemas/
    coloquio.py          # DTOs con extra='forbid'
  api/v1/routers/
    coloquios/
      __init__.py
      convocatorias.py   # Endpoints gestión (COORDINADOR/ADMIN)
      reservas.py        # Endpoints reserva/cancelación (ALUMNO)
      resultados.py      # Endpoints resultados (COORDINADOR/ADMIN)
  alembic/versions/
    009_coloquios.py     # Migración de las 4 tablas
```

Cada archivo de router < 150 LOC. Cada archivo de modelo < 200 LOC. El servicio puede crecer hasta 500 LOC; si supera, se extrae `cupo_service.py`.

### D6 — Permisos RBAC nuevos

| Permiso | Roles | Endpoints |
|---------|-------|-----------|
| `coloquios:gestionar` | COORDINADOR, ADMIN | CRUD convocatorias, importar alumnos, resultados |
| `coloquios:reservar` | ALUMNO | Reservar/cancelar turno propio, ver reservas propias |

Estos permisos se agregan a la semilla de `Permiso` existente en C-07. No rompen el schema RBAC actual.

### D7 — Auditoría: cuatro nuevos códigos de acción

| Código | Trigger |
|--------|---------|
| `COLOQUIO_CREAR` | Creación de convocatoria |
| `COLOQUIO_ALUMNO_IMPORTAR` | Importación de alumnos habilitados |
| `COLOQUIO_RESERVA_CREAR` | Reserva de turno por ALUMNO |
| `COLOQUIO_RESULTADO_REGISTRAR` | Registro de nota final |
| `COLOQUIO_RESULTADO_MODIFICAR` | Modificación de nota final |

Se registran via el helper `audit.py` existente (C-05).

## Risks / Trade-offs

- **[Riesgo] Escalabilidad de SELECT FOR UPDATE bajo alta concurrencia** → Para el volumen académico esperado (decenas de alumnos concurrentes máximo) es aceptable. Si el sistema escala a miles de reservas simultáneas, migrar a cola de reservas asíncrona. Mitigation: monitorear p95 de latencia del endpoint de reserva.

- **[Riesgo] `dias_disponibles` como cupo lógico sin fecha específica** → El modelo actual no asigna un día de semana/hora específica a cada reserva. Si el producto requiere que el alumno elija un día y hora concreto, se necesita ampliar `ReservaEvaluacion` con `fecha_reservada`. Mitigation: el campo `fecha_hora` ya está definido en E14 como `nullable`; se puede activar sin migración destructiva.

- **[Riesgo] Tabla `evaluacion_alumno` no está en E14** → Es necesaria para F7.2 pero no está explícitamente en el modelo de datos de la KB. Representa un delta de diseño respecto a la KB. Mitigation: documentar en el spec como decisión explícita; la alternativa (JSONB) tiene peores tradeoffs.

- **[Trade-off] Cupos calculados on-the-fly vs desnormalizados** → Queries con `COUNT()` son más lentas que leer un campo. Para volúmenes académicos normales (<1000 reservas por convocatoria) la diferencia es insignificante. Si se convierte en cuello de botella, agregar un campo `reservas_count` con trigger o mantenerlo en caché.

## Migration Plan

1. Crear `009_coloquios.py` con `op.create_table` para: `evaluacion`, `evaluacion_alumno`, `reserva_evaluacion`, `resultado_evaluacion`.
2. Agregar FKs hacia `materia`, `cohorte`, `usuario` (tablas ya existentes).
3. Agregar semilla de permisos RBAC (`coloquios:gestionar`, `coloquios:reservar`) en el script de seed o como data migration en la misma `009`.
4. Rollback: `op.drop_table` en el `downgrade()` en orden inverso (respetando FKs).
5. No hay datos de producción que migrar (módulo nuevo).

## Open Questions

- **OQ-1** — ¿El ALUMNO puede elegir un día y hora específico al reservar, o simplemente "reserva" sin horario? La KB dice `fecha_hora` en `ReservaEvaluacion` pero FL-07 habla de "día disponible" sin hora. Impacto: si se necesita selección de horario, hay que añadir lógica de disponibilidad por slot de tiempo. **Recomendación provisional:** implementar sin `fecha_hora` (nullable) en MVP; el COORDINADOR asigna el día manualmente post-reserva.

- **OQ-2** — ¿El COORDINADOR puede cancelar la reserva de un alumno manualmente (no solo el alumno)? FL-07 menciona solo cancela el alumno. Pero F7.5 menciona "agenda de reservas activas por convocatoria". **Recomendación provisional:** implementar cancelación solo por ALUMNO (su propia) en MVP; COORDINADOR tiene visibilidad de la agenda pero no cancela directamente.

- **OQ-3** — ¿El ALUMNO puede tener reservas en múltiples convocatorias a la vez, o solo una activa por materia? La KB no lo especifica. **Recomendación provisional:** una reserva activa por convocatoria (no por materia); el alumno puede estar en múltiples convocatorias de distintas materias.
