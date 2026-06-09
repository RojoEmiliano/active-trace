## 1. Modelos ORM

- [x] 1.1 Crear `backend/app/models/version_padron.py`: clase `VersionPadron` con `UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin`; campos `materia_id (FK)`, `cohorte_id (FK)`, `cargado_por (FK → Usuario)`, `cargado_at (DateTime)`, `activa (Boolean, default False)`; `UniqueConstraint` parcial en PostgreSQL para `(tenant_id, materia_id, cohorte_id)` cuando `activa=True`
- [x] 1.2 Crear `backend/app/models/entrada_padron.py`: clase `EntradaPadron` con `UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin`; campos `version_id (FK → VersionPadron)`, `usuario_id (FK → Usuario, nullable)`, `nombre (String)`, `apellidos (String)`, `email (EncryptedString)`, `email_lookup_hash (String, index)`, `comision (String, nullable)`
- [x] 1.3 Agregar ambos modelos a `backend/app/models/__init__.py`

## 2. Migración Alembic

- [x] 2.1 Crear `backend/alembic/versions/0005_version_padron_entrada_padron.py` con `upgrade()` que crea `version_padron` y `entrada_padron`; `downgrade()` hace `DROP TABLE` en orden inverso (entrada_padron primero por FK)
- [x] 2.2 Agregar índice en `entrada_padron(tenant_id, version_id)` y en `version_padron(tenant_id, materia_id, cohorte_id)`

## 3. Repositorios

- [x] 3.1 Crear `backend/app/repositories/version_padron_repo.py` con `VersionPadronRepository(BaseRepository[VersionPadron])`; método `get_activa(materia_id, cohorte_id)` → VersionPadron | None; método `desactivar_activa(materia_id, cohorte_id)` → None (UPDATE activa=False)
- [x] 3.2 Crear `backend/app/repositories/entrada_padron_repo.py` con `EntradaPadronRepository(BaseRepository[EntradaPadron])`; método `list_by_version(version_id)` → list[EntradaPadron]; método `vaciar_tripleta(materia_id, cohorte_id)` → int (rowcount soft-delete)

## 4. Cliente Moodle WS

- [x] 4.1 Crear `backend/app/integrations/moodle_ws.py` con clase `MoodleWSClient(base_url, token, timeout=10)`; método `async get_enrolled_users(course_id) -> list[dict]` usando `httpx.AsyncClient`
- [x] 4.2 Agregar manejo de errores en `MoodleWSClient`: `httpx.RequestError` o respuesta HTTP non-2xx → reintento 1 vez → `HTTPException(502)` con detalle del error original
- [x] 4.3 Agregar método `async get_course_grades(course_id) -> list[dict]` (usado por C-10; implementar ahora para no romper la interfaz)

## 5. Parser de archivos

- [x] 5.1 Crear `backend/app/services/padron_parser.py` con función `parse_padron_file(file_bytes, filename) -> tuple[list[dict], list[str]]` (filas parseadas, warnings); soporta `.xlsx` (openpyxl) y `.csv` (csv.DictReader, utf-8-sig); columnas esperadas case-insensitive: nombre, apellidos, email, comision
- [x] 5.2 Implementar validación: filas con email vacío → warning + skip; límite 5000 filas → ValueError; extensión no soportada → ValueError
- [x] 5.3 Normalizar email en el parser: lowercase + strip

## 6. PadronService

- [x] 6.1 Crear `backend/app/services/padron_service.py` con clase `PadronService(session, tenant_id)`
- [x] 6.2 Implementar `preview(file_bytes, filename) -> dict`: llama al parser, retorna `{"filas": N, "warnings": [...], "preview": primeras_10}`; sin persistir
- [x] 6.3 Implementar `cargar(materia_id, cohorte_id, file_bytes, filename, actor_id) -> VersionPadron`: parse → desactivar activa anterior → crear VersionPadron → crear EntradaPadron (cifrar email, calcular email_lookup_hash, linkear usuario_id si email coincide con Usuario existente) → audit PADRON_CARGAR
- [x] 6.4 Implementar `vaciar(materia_id, cohorte_id, actor_id) -> int`: soft-delete EntradaPadron + desactivar VersionPadron de la tripleta → audit PADRON_VACIAR; retorna cantidad de entradas vaciadas
- [x] 6.5 Implementar `sync_moodle(materia_id, cohorte_id, course_id, actor_id) -> VersionPadron`: llama `MoodleWSClient.get_enrolled_users(course_id)` → mapea respuesta Moodle → llama `cargar()` internamente → audit PADRON_SYNC_MOODLE
- [x] 6.6 Implementar `historial(materia_id, cohorte_id) -> list[VersionPadron]`: list_by_filtro ordenado por `cargado_at DESC`

## 7. Schemas Pydantic

- [x] 7.1 Crear `backend/app/schemas/padron.py` con `VersionPadronRead` (id, materia_id, cohorte_id, cargado_por, cargado_at, activa, count_entradas), `EntradaPadronRead` (id, version_id, usuario_id, nombre, apellidos, comision, activa_version), `PadronCargaPreview` (filas, warnings, preview list), `PadronSyncMoodleInput` (materia_id, cohorte_id, course_id); todos `ConfigDict(extra='forbid')`

## 8. Router `/api/v1/padron`

- [x] 8.1 Crear `backend/app/api/v1/routers/padron.py` con `APIRouter(prefix="/api/v1/padron", tags=["padron"])`
- [x] 8.2 `POST /cargar?confirmar=false` — `require_permission("padron:cargar")`; acepta `UploadFile` + form data (`materia_id`, `cohorte_id`, `confirmar: bool = False`); llama `service.preview` o `service.cargar` según `confirmar`; retorna 200 (preview) o 201 (cargado)
- [x] 8.3 `POST /vaciar` — `require_permission("padron:cargar")`; body `{materia_id, cohorte_id}`; retorna `{"vaciadas": N}`
- [x] 8.4 `POST /sync-moodle` — `require_permission("padron:cargar")`; body `EquipoSyncMoodleInput`; retorna 201 VersionPadronRead
- [x] 8.5 `GET /versiones` — `require_permission("padron:ver")`; query params `materia_id`, `cohorte_id`; retorna `list[VersionPadronRead]`
- [x] 8.6 `GET /preview` — `require_permission("padron:ver")`; query params `materia_id`, `cohorte_id`; retorna `list[EntradaPadronRead]` de la versión activa
- [x] 8.7 Registrar router en `backend/app/main.py`

## 9. Dependencia openpyxl

- [x] 9.1 Agregar `openpyxl` a `pyproject.toml` en la sección de dependencias del proyecto (no en dev-dependencies)

## 10. Tests — Strict TDD

- [x] 10.1 Crear `tests/test_version_padron_repo.py`: get_activa retorna la activa; desactivar_activa pone activa=False; segunda carga desactiva la primera (≥3 casos)
- [x] 10.2 Crear `tests/test_padron_parser.py`: parse xlsx con columnas correctas; parse csv con BOM; fila sin email → warning + skip; >5000 filas → ValueError; extensión no soportada → ValueError (≥5 casos)
- [x] 10.3 Crear `tests/test_padron_service.py`: cargar crea VersionPadron + N EntradaPadron; segunda carga desactiva primera; vaciar soft-delete entradas; cargar_linkea_usuario si email coincide (≥4 casos)
- [x] 10.4 Crear `tests/test_moodle_ws.py`: llamada exitosa retorna lista; timeout → HTTPException 502; HTTP 500 → 502; retry antes de propagar (≥4 casos, mock httpx)
- [x] 10.5 Crear `tests/test_padron_router.py`: E2E preview retorna 200; E2E cargar retorna 201; vaciar retorna 200; sin permiso → 403; aislamiento tenant (≥5 casos)

## 11. Verificación final

- [x] 11.1 Suite completa `pytest backend/ -x --tb=short`; todos los tests existentes siguen pasando
- [x] 11.2 Coverage ≥80% con `pytest --cov=app`
