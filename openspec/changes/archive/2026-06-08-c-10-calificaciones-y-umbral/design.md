## Context

El sistema ya tiene el padrón de alumnos (C-09) y el equipo docente (C-08). El siguiente paso del camino crítico es procesar las calificaciones provenientes del LMS. Los datos llegan como archivos exportados (xlsx/csv) con columnas heterogéneas: algunas son actividades numéricas, otras textuales, y otras son columnas de metadatos (nombre, email, etc.) que deben descartarse automáticamente.

El campo `aprobado` en `Calificacion` es DERIVADO, no input del usuario — se recalcula cada vez que cambia el umbral de la materia. Esta es la decisión central de diseño.

## Goals / Non-Goals

**Goals:**
- Modelos `Calificacion` y `UmbralMateria` con migraciones Alembic.
- Parser de archivo LMS: detecta columnas numéricas (RN-01) y textuales (RN-02), ignora columnas de metadatos.
- Endpoint de importación con vista previa y selección de actividades.
- Endpoint de importación de reporte de finalización (F1.2).
- CRUD de umbral por asignación, con default 60%.
- Campo `aprobado` derivado calculado en el service (no en el modelo ORM).
- Audit `CALIFICACIONES_IMPORTAR` en toda importación.
- Tests Strict TDD: derivación `aprobado`, importación preview, selección de actividades, aislamiento tenant, umbral por asignación.

**Non-Goals:**
- Cómputo de atrasados (C-11).
- Rankeo de actividades (C-11).
- UI/frontend (C-22/23).
- Recalculación automática de `aprobado` al cambiar el umbral (diferido a C-11).

## Decisions

### D1 — `aprobado` se deriva y se persiste en `Calificacion`

**Decisión**: calcular `aprobado` en el service al momento de importar y persistirlo como columna booleana en la tabla.

**Alternativa descartada**: calcular `aprobado` en tiempo de consulta (columna generada SQL o property ORM). Descartada porque: (a) requiere JOIN con `UmbralMateria` en cada query analítico; (b) complica la migración cuando cambia el umbral; (c) SQLAlchemy async con columnas generadas tiene soporte limitado.

**Trade-off**: cuando el PROFESOR cambia el umbral, los `aprobado` existentes quedan desactualizados hasta la próxima importación. Aceptable en C-10; C-11 puede agregar `recalcular_aprobados()` si se necesita.

---

### D2 — Detección de columnas actividad vs. metadato

**Decisión**: columnas consideradas actividad si NO están en la lista de columnas de metadatos conocidas (`nombre`, `apellido`, `apellidos`, `email`, `id`, `dni`, `legajo`, `comision`, `grupo`). Todo lo demás se asume actividad.

**Alternativa descartada**: heurística por contenido (ej: columnas con >50% valores numéricos). Descartada por complejidad y falsos positivos en archivos con notas textuales parciales.

**Consecuencia**: el PROFESOR puede desmarcar columnas no deseadas en la vista previa.

---

### D3 — UmbralMateria con scope asignacion_id

**Decisión**: `UmbralMateria` tiene FK a `asignacion_id` (no solo a `materia_id`). Esto permite que dos profesores de la misma materia tengan umbrales distintos.

**Alternativa descartada**: umbral por `materia_id` global. Descartada por RN-03 ("umbral por asignación, no afecta otros docentes").

**Consecuencia**: para buscar el umbral de una calificación, el service debe recibir `asignacion_id` además de `materia_id`.

---

### D4 — Importación de reporte de finalización como endpoint separado

**Decisión**: `POST /api/v1/calificaciones/importar-finalizacion` — endpoint dedicado para el reporte de finalización (F1.2). Retorna lista de alumnos con TPs entregados pero sin nota.

**Alternativa**: flag en el endpoint de importación de calificaciones. Descartada porque el formato de archivo es diferente y la semántica es distinta (no persiste calificaciones).

---

### D5 — Selección de actividades vía lista de nombres

**Decisión**: el endpoint `POST /cargar?confirmar=true` acepta body con `actividades: list[str]` — los nombres de columnas seleccionadas por el usuario. El service filtra las filas importadas para incluir solo esas actividades.

**Alternativa**: filtrado en el frontend sin round-trip. Descartada porque el backend debe validar que las actividades existen en el archivo (SSOT).

## Risks / Trade-offs

- **`aprobado` stale tras cambio de umbral** → Aceptable en C-10; C-11 puede introducir `recalcular_aprobados()`.
- **Columnas con nombres ambiguos mal detectadas** → La vista previa permite corrección manual por el PROFESOR antes de confirmar.
- **Archivo LMS con formato no estándar** → ValueError en el parser + 422 al cliente; el PROFESOR debe exportar en formato estándar desde Moodle.
- **EntradaPadron no encontrada para un email del LMS** → `entrada_padron_id` queda nullable; la calificación se registra igualmente con `entrada_padron_id = NULL`.
