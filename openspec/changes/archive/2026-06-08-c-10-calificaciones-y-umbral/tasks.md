## 1. Modelos ORM

- [x] 1.1 Crear `backend/app/models/calificacion.py`: clase `Calificacion` con `UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin`; campos `entrada_padron_id (FK → EntradaPadron, nullable)`, `materia_id (FK → Materia)`, `asignacion_id (FK → Asignacion)`, `actividad (String(300))`, `nota_numerica (Numeric(8,2), nullable)`, `nota_textual (String(200), nullable)`, `aprobado (Boolean)`, `origen (Enum: Importado|Manual)`, `importado_at (DateTime, nullable)`; índice `(tenant_id, materia_id, asignacion_id)`
- [x] 1.2 Crear `backend/app/models/umbral_materia.py`: clase `UmbralMateria` con `UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin`; campos `asignacion_id (FK → Asignacion, unique per tenant)`, `materia_id (FK → Materia)`, `umbral_pct (Integer, default 60)`, `valores_aprobatorios (ARRAY(String), default ["Satisfactorio","Supera lo esperado"])`; `UniqueConstraint(tenant_id, asignacion_id)`
- [x] 1.3 Agregar ambos modelos a `backend/app/models/__init__.py`

## 2. Migración Alembic

- [x] 2.1 Crear `backend/alembic/versions/20260607_0300_006_calificacion_umbral_materia.py` con `upgrade()` que crea `calificacion` y `umbral_materia`; `downgrade()` hace `DROP TABLE` en orden inverso; incluir el `Enum` de origen y el índice `(tenant_id, materia_id, asignacion_id)` en `calificacion`

## 3. Repositorios

- [x] 3.1 Crear `backend/app/repositories/calificacion_repo.py` con `CalificacionRepository(BaseRepository[Calificacion])`; métodos: `list_by_materia_asignacion(materia_id, asignacion_id)`, `list_by_entrada_padron(entrada_padron_id)`, `save_all(calificaciones)`, `vaciar_asignacion(materia_id, asignacion_id) -> int` (soft-delete)
- [x] 3.2 Crear `backend/app/repositories/umbral_materia_repo.py` con `UmbralMateriaRepository(BaseRepository[UmbralMateria])`; métodos: `get_by_asignacion(asignacion_id) -> UmbralMateria | None`, `save(umbral) -> UmbralMateria`, `update(umbral_id, data) -> UmbralMateria`

## 4. Parser de archivo LMS

- [x] 4.1 Crear `backend/app/services/calificacion_parser.py` con función `parse_calificacion_file(file_bytes, filename) -> tuple[list[str], list[dict], list[str]]` (actividades detectadas, filas parseadas, warnings); reutiliza lógica de `padron_parser.py`; detecta columnas metadato vs. actividad (D2 del design); soporta xlsx y csv (utf-8-sig)
- [x] 4.2 Implementar detección de tipo de nota por columna: numérica si todos los valores no-vacíos son convertibles a float; textual si no. Retornar junto con el nombre de la actividad el tipo detectado `("numerica" | "textual")`

## 5. CalificacionService

- [x] 5.1 Crear `backend/app/services/calificacion_service.py` con clase `CalificacionService(session, tenant_id)`
- [x] 5.2 Implementar `preview(file_bytes, filename) -> dict`: llama parser, retorna `{"actividades": [...], "warnings": [...], "preview": primeras_10_filas}` sin persistir
- [x] 5.3 Implementar `cargar(materia_id, asignacion_id, file_bytes, filename, actividades_seleccionadas, actor_id) -> int`: parse → filtra actividades seleccionadas → para cada fila/actividad crea `Calificacion` con `aprobado` derivado (via `_derive_aprobado`) → `save_all` → audit `CALIFICACIONES_IMPORTAR`; retorna count
- [x] 5.4 Implementar `_derive_aprobado(nota_numerica, nota_textual, umbral) -> bool`: lógica de derivación según D1 del design — numérica vs. umbral_pct, textual vs. valores_aprobatorios
- [x] 5.5 Implementar `importar_finalizacion(materia_id, asignacion_id, file_bytes, filename) -> list[dict]`: parse el reporte de finalización, cruza con `Calificacion` existente, retorna alumnos con actividades finalizadas sin nota
- [x] 5.6 Implementar `listar(materia_id, asignacion_id) -> list[Calificacion]`

## 6. UmbralService

- [x] 6.1 Crear `backend/app/services/umbral_service.py` con clase `UmbralService(session, tenant_id)`
- [x] 6.2 Implementar `get_or_default(asignacion_id) -> UmbralMateria`: si existe retorna el registro; si no, retorna objeto en memoria con defaults (no persiste)
- [x] 6.3 Implementar `crear(asignacion_id, materia_id, umbral_pct, valores_aprobatorios, actor_id) -> UmbralMateria`
- [x] 6.4 Implementar `actualizar(umbral_id, umbral_pct, valores_aprobatorios, actor_id) -> UmbralMateria`

## 7. Schemas Pydantic

- [x] 7.1 Crear `backend/app/schemas/calificacion.py` con:
  - `CalificacionRead`: id, entrada_padron_id, materia_id, asignacion_id, actividad, nota_numerica, nota_textual, aprobado, origen, importado_at
  - `CalificacionPreview`: actividades (list[dict con nombre+tipo]), warnings, preview
  - `CalificacionCargarInput`: materia_id, asignacion_id, actividades_seleccionadas (list[str])
  - `FinalizacionItem`: alumno_email, actividad (sin FK — solo datos del archivo)
  - Todos: `ConfigDict(extra='forbid')`
- [x] 7.2 Crear `backend/app/schemas/umbral.py` con:
  - `UmbralMateriaRead`: id, asignacion_id, materia_id, umbral_pct, valores_aprobatorios
  - `UmbralMateriaCreate`: asignacion_id, materia_id, umbral_pct (default 60), valores_aprobatorios (default list)
  - `UmbralMateriaUpdate`: umbral_pct, valores_aprobatorios (ambos opcionales)
  - Todos: `ConfigDict(extra='forbid')`

## 8. Routers

- [x] 8.1 Crear `backend/app/api/v1/routers/calificaciones.py` con `APIRouter(prefix="/api/v1/calificaciones", tags=["calificaciones"])`
- [x] 8.2 `POST /importar?confirmar=false` → preview 200; `?confirmar=true` acepta body JSON `CalificacionCargarInput` + `UploadFile` → 201 con count; `require_permission("calificaciones:importar")`
- [x] 8.3 `POST /importar-finalizacion` → list[FinalizacionItem] 200; `require_permission("calificaciones:importar")`
- [x] 8.4 `GET /` → `list[CalificacionRead]`; query params `materia_id`, `asignacion_id`; `require_permission("calificaciones:ver")`
- [x] 8.5 Crear `backend/app/api/v1/routers/umbral.py` con `APIRouter(prefix="/api/v1/umbral", tags=["umbral"])`
- [x] 8.6 `GET /?asignacion_id=<id>` → `UmbralMateriaRead` (o defaults); `require_permission("calificaciones:ver")`
- [x] 8.7 `POST /` → `UmbralMateriaRead` 201; `require_permission("calificaciones:importar")`
- [x] 8.8 `PUT /{id}` → `UmbralMateriaRead` 200; `require_permission("calificaciones:importar")`
- [x] 8.9 Registrar ambos routers en `backend/app/main.py`

## 9. Tests — Strict TDD

- [x] 9.1 Crear `tests/test_calificacion_parser.py`: detecta actividades numéricas; detecta actividades textuales; ignora columnas metadato; fila sin email → warning; >5000 filas → ValueError (≥5 casos)
- [x] 9.2 Crear `tests/test_calificacion_service.py`: `_derive_aprobado` numérica >= umbral → True; `_derive_aprobado` numérica < umbral → False; `_derive_aprobado` textual en conjunto → True; `_derive_aprobado` textual fuera → False; cargar crea N Calificacion; sin umbral usa defaults (≥6 casos)
- [x] 9.3 Crear `tests/test_umbral_service.py`: get_or_default sin umbral retorna defaults; get_or_default con umbral retorna el persistido; crear umbral persiste; actualizar umbral (≥4 casos)
- [x] 9.4 Crear `tests/test_calificaciones_router.py`: E2E preview 200; E2E cargar 201; GET lista 200; sin permiso 403; aislamiento tenant (≥5 casos)

## 10. Verificación final

- [x] 10.1 Suite completa `pytest backend/ -x --tb=short`; todos los tests existentes siguen pasando
- [x] 10.2 Coverage ≥80% con `pytest --cov=app`
