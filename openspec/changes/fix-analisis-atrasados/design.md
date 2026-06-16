## Context

`AnalisisService` en `backend/app/services/analisis_service.py` implementa RN-06 (alumno atrasado = actividad faltante O nota < umbral). El servicio tiene dos bugs silenciosos:

**Bug 1 — Umbral no determinístico** (`_get_umbral_defaults`, línea ~341)
`calcular_atrasados` llama a `_get_umbral_defaults(materia_id, cohorte_id)` que hace `SELECT id FROM asignacion ... LIMIT 1` sin `ORDER BY`. En una materia con dos docentes (PROFESOR con umbral=60, TUTOR con umbral=70), el umbral que llega al evaluador depende del orden interno de PostgreSQL — no determinístico. Todos los alumnos se evalúan con el mismo umbral incorrecto para algunos docentes.

**Bug 2 — Precisión numérica** (`_es_aprobado`, línea ~377)
`cal.nota_numerica >= umbral_pct` compara un `Decimal` (de la columna ORM) con un `int` Python. SQLAlchemy 2.0 retorna columnas `NUMERIC` como `Decimal`. Si la fuente upstream entrega `Decimal("59.9999999")` por redondeo de punto flotante, un alumno con nota exactamente en el umbral puede quedar como atrasado. Sin normalización explícita, la comparación es frágil.

**Estado actual del router** (`backend/app/api/v1/routers/analisis.py:41-51`)
```python
@router.get("/atrasados", response_model=list[AlumnoAtrasadoSchema])
async def get_atrasados(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    ...
):
    return await service.calcular_atrasados(materia_id, cohorte_id)
```
No hay `asignacion_id`; la selección de umbral queda delegada al servicio sin contexto del docente activo.

## Goals / Non-Goals

**Goals:**
- El endpoint `GET /api/v1/analisis/atrasados` acepta `asignacion_id` opcional; si se provee, usa el umbral de esa asignación exacta.
- `_es_aprobado()` normaliza a `Decimal` antes de comparar; el umbral exacto (nota=60, umbral=60) es siempre aprobado.
- Retrocompatibilidad total: sin `asignacion_id` el comportamiento legacy (primer umbral encontrado) se preserva, documentado explícitamente en el código.
- Tests triangulados cubren todos los casos de borde especificados.

**Non-Goals:**
- Cambiar la semántica del LIMIT 1 del fallback legacy (queda como está, solo se documenta).
- Modificar otros endpoints de análisis (ranking, reporte, notas-finales, tps-sin-corregir).
- Cambios al modelo `UmbralMateria` o migraciones de base de datos.
- Validar que `asignacion_id` pertenece al tenant (eso ya lo hace el repository vía `tenant_id` filter).

## Decisions

### Decisión 1: `asignacion_id` como query param opcional en el router, propagado al service

**Alternativas consideradas:**
- A) Solo arreglar la comparación numérica; ignorar el problema del umbral. → Incompleto: RN-06 sigue violado en escenarios multi-docente.
- B) Extraer `asignacion_id` del JWT (del docente autenticado). → Requiere que el JWT incluya la asignación activa — no es el modelo de auth actual; introduce acoplamiento entre auth y analisis.
- C) **Elegida**: query param `Optional[uuid.UUID]` en el router, pasado a `calcular_atrasados(materia_id, cohorte_id, asignacion_id=None)`. Simple, retrocompatible, testeable sin mocks de auth.

**Cambios requeridos:**
```python
# router:
async def get_atrasados(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID | None = Query(default=None),
    ...
)

# service:
async def calcular_atrasados(
    self,
    materia_id: uuid.UUID,
    cohorte_id: uuid.UUID,
    asignacion_id: uuid.UUID | None = None,
) -> list[AlumnoAtrasadoSchema]:
    ...
    umbral_pct, valores_aprobatorios = await self._get_umbral_defaults(
        materia_id, cohorte_id, asignacion_id=asignacion_id
    )
```

### Decisión 2: `_get_umbral_defaults` acepta `asignacion_id` opcional; con él bypasea el SELECT de asignación

**Alternativas consideradas:**
- A) Siempre requerir `asignacion_id`. → Breaking change; rompe callers sin ese contexto.
- B) **Elegida**: si `asignacion_id` está presente, ir directo a `get_umbral_by_asignacion(asignacion_id)`. Si no, mantener el LIMIT 1 legacy (documentado como "MVP fallback").

```python
async def _get_umbral_defaults(
    self,
    materia_id: uuid.UUID,
    cohorte_id: uuid.UUID,
    asignacion_id: uuid.UUID | None = None,
) -> tuple[int, list[str]]:
    if asignacion_id is not None:
        umbral = await self._repo.get_umbral_by_asignacion(asignacion_id)
        if umbral:
            return umbral.umbral_pct, umbral.valores_aprobatorios
        return _DEFAULT_UMBRAL_PCT, list(_DEFAULT_VALORES_APROBATORIOS)
    # Legacy fallback: primer umbral disponible (no determinístico si hay múltiples asignaciones)
    ...  # código existente sin cambios
```

### Decisión 3: Normalización a `Decimal` en `_es_aprobado`

**Alternativas consideradas:**
- A) Convertir `umbral_pct` a `float`. → `float` tiene menos precisión que `Decimal`; no resuelve el problema de raíz.
- B) Redondear `nota_numerica` a 2 decimales antes de comparar. → Cambia el valor; puede introducir otros errores.
- C) **Elegida**: `Decimal(str(nota_numerica)) >= Decimal(str(umbral_pct))`. `str()` previene la conversión directa `float→Decimal` que hereda el error de representación binaria. Esta es la práctica estándar de Python para comparaciones monetarias/educativas exactas.

```python
def _es_aprobado(cal, umbral_pct, valores_aprobatorios) -> bool:
    if cal.nota_numerica is not None:
        return Decimal(str(cal.nota_numerica)) >= Decimal(str(umbral_pct))
    ...
```

`Decimal` ya está importado en el módulo (o se agrega el import si falta).

## Risks / Trade-offs

**[Riesgo] `asignacion_id` opcional puede dar falsa sensación de seguridad al caller** → Mitigación: documentar explícitamente en el docstring de `calcular_atrasados` que sin `asignacion_id` el umbral es no determinístico en escenarios multi-docente. El frontend debería siempre pasar `asignacion_id` cuando lo conoce.

**[Riesgo] `Decimal(str(x))` es más lento que `x >= y`** → Impacto negligible: la función se llama O(alumnos × actividades) por request, no en hot loops de procesamiento masivo.

**[Riesgo] El fallback LIMIT 1 sigue siendo no determinístico** → Aceptado: documentado como comportamiento legacy hasta que todos los callers provean `asignacion_id`. No se elimina en este change para no romper código existente.

**[Trade-off] No se agrega schema de request formal (Pydantic model)** → Los query params en FastAPI se validan directamente con `Query(...)`. Agregar un schema sería overhead sin beneficio en este caso dado que el endpoint ya tiene 2 params opcionales + 1 nuevo. Se mantiene el estilo existente del router.

## Migration Plan

1. Modificar `_es_aprobado()` (puro, sin estado) → cambio atómico, sin efectos secundarios.
2. Modificar `_get_umbral_defaults()` para aceptar `asignacion_id` opcional.
3. Modificar `calcular_atrasados()` para propagar `asignacion_id`.
4. Modificar el router para aceptar el nuevo query param.
5. Agregar/actualizar tests.

Sin migraciones de base de datos. Sin cambios de configuración. Deploy directo.

**Rollback**: revertir los 4 archivos modificados. No hay cambios de esquema que necesiten rollback separado.

## Open Questions

- **Q: ¿El frontend ya conoce la `asignacion_id` del docente autenticado?** Si no, debería obtenerla de `/api/v1/asignaciones/me` antes de llamar al endpoint. Fuera del scope de este change pero relevante para el plan de roll-out.
- **Q: ¿Debería el router validar que `asignacion_id` corresponde al tenant del docente autenticado?** El repository ya filtra por `tenant_id`, pero una validación explícita a nivel router daría error 403 más descriptivo. Dejado para un change de hardening separado.
