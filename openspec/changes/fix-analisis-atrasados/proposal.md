## Why

`AnalisisService` viola RN-06 de dos formas: (1) cuando una materia tiene múltiples docentes con umbrales distintos, todos los alumnos se evalúan con el umbral del primer registro que devuelve el query (sin ORDER BY determinístico), ignorando el umbral del docente que solicita el análisis; (2) la comparación `nota_numerica >= umbral_pct` opera sobre tipos mixtos (`Decimal` vs `int`) sin normalización, lo que puede marcar como atrasado a un alumno cuya nota es exactamente igual al umbral por imprecisión de punto flotante. Ambos bugs producen resultados silenciosamente incorrectos en producción y deben corregirse antes de que el módulo de análisis se use en entornos multi-docente reales.

## What Changes

- El endpoint `GET /api/v1/analisis/atrasados` acepta un parámetro opcional `asignacion_id`. Si se provee, el servicio resuelve el umbral de esa asignación específica; si no se provee, mantiene el comportamiento actual de fallback al primer umbral encontrado (documentado como comportamiento legacy).
- `_get_umbral_defaults()` en `AnalisisService` cambia su `LIMIT 1` sin orden determinístico por una búsqueda que acepta `asignacion_id` opcional como parámetro de filtro explícito.
- `_es_aprobado()` normaliza ambos operandos a `Decimal` antes de la comparación: `Decimal(str(cal.nota_numerica)) >= Decimal(str(umbral_pct))`.
- Schema de request del endpoint de atrasados añade campo `asignacion_id: Optional[UUID]`.
- Tests nuevos cubren: umbral exacto (60.0 con umbral=60 → aprobado), justo debajo (59.99 → atrasado), múltiples docentes aislados, ausencia de `asignacion_id` preserva comportamiento existente.

## Capabilities

### New Capabilities
- (ninguna — este change no introduce capacidades nuevas)

### Modified Capabilities
- `analisis-atrasados`: la semántica de resolución del umbral cambia: el endpoint ahora acepta `asignacion_id` para seleccionar el umbral del docente correcto, y la comparación numérica se normaliza para garantizar comportamiento correcto en el umbral exacto.

## Impact

- **Archivos afectados**:
  - `backend/app/services/analisis_service.py` — `_get_umbral_defaults()` y `_es_aprobado()`
  - `backend/app/routers/analisis_router.py` — query param `asignacion_id`
  - `backend/app/schemas/analisis_schemas.py` — campo `asignacion_id: Optional[UUID]` en request schema
  - `backend/tests/test_analisis_service.py` (o equivalente) — tests nuevos y triangulación
- **APIs**: `GET /api/v1/analisis/atrasados` — cambio retrocompatible (parámetro opcional)
- **Base de datos**: sin migraciones — `UmbralMateria` y su estructura no cambian
- **Dependencias externas**: ninguna
