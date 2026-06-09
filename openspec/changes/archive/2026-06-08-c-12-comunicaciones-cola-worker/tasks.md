## 1. Modelo y Migración

- [x] 1.1 Crear `backend/app/models/comunicacion.py`: modelo `Comunicacion` con `CryptoField` en `destinatario`, ENUM `ComunicacionEstado` (Pendiente/Enviando/Enviado/Fallido/Cancelado), campo `lote_id UUID`, `intentos int default 0`, `enviado_at`, TenantMixin, SoftDeleteMixin
- [x] 1.2 Crear migración Alembic `0NN_comunicacion.py`: ENUM `comunicacion_estado`, tabla `comunicaciones` con índice `(tenant_id, lote_id, estado)`, semillas de permisos `comunicacion:enviar` (PROFESOR, COORDINADOR, ADMIN) y `comunicacion:aprobar` (COORDINADOR, ADMIN)
- [x] 1.3 Importar `Comunicacion` en `backend/app/models/__init__.py`

## 2. Schemas Pydantic

- [x] 2.1 Crear `backend/app/schemas/comunicacion.py`: `PlantillaSchema` (asunto, cuerpo con variables), `PreviewRequestSchema` (plantilla + alumno_ids), `PreviewItemSchema` (alumno_id, asunto_renderizado, cuerpo_renderizado), `PreviewResponseSchema` (lista de items)
- [x] 2.2 Agregar a `comunicacion.py`: `ComunicacionCreateSchema` (lote_id, alumno_ids, plantilla), `ComunicacionResponseSchema` (id, estado, enviado_por, materia_id, asunto, estado, lote_id, enviado_at), `PanelFiltrosSchema` (estado, lote_id, materia_id, desde, hasta)
- [x] 2.3 Agregar a `comunicacion.py`: `AprobacionLoteSchema` (lote_id, accion: aprobar|cancelar), `AprobacionIndividualSchema` (accion: aprobar|cancelar)

## 3. Repository

- [x] 3.1 Crear `backend/app/repositories/comunicacion_repo.py`: `ComunicacionRepository` con `create_lote(tenant_id, enviado_por_id, materia_id, plantilla, alumno_data) → list[Comunicacion]`
- [x] 3.2 Agregar a repo: `get_pendientes_por_lote(tenant_id, lote_id) → list[Comunicacion]`, `get_by_id(tenant_id, id) → Comunicacion | None`
- [x] 3.3 Agregar a repo: `update_estado(comunicacion, nuevo_estado)`, `list_by_filtros(tenant_id, filtros: PanelFiltrosSchema) → list[Comunicacion]`
- [x] 3.4 Agregar a repo: `get_enviando_activos() → list[Comunicacion]` (SELECT FOR UPDATE SKIP LOCKED, sin scope de tenant — el worker opera globalmente), `get_enviando_bloqueados(cutoff: datetime) → list[Comunicacion]` (para recovery)

## 4. Service

- [x] 4.1 Crear `backend/app/services/comunicacion_service.py`: `ComunicacionService` con `generar_preview(plantilla, alumno_ids, materia_id, tenant_id) → PreviewResponseSchema` — resuelve variables desde datos del alumno/materia
- [x] 4.2 Agregar: `encolar_lote(tenant_id, enviado_por_id, materia_id, alumno_ids, plantilla) → str (lote_id)` — genera lote_id UUID, crea N Comunicacion via repo
- [x] 4.3 Agregar: `aprobar_lote(tenant_id, lote_id, accion: str)` y `gestionar_individual(tenant_id, comunicacion_id, accion: str)` — delegan en `_validar_transicion`
- [x] 4.4 Agregar: `_validar_transicion(comunicacion, nuevo_estado)` — tabla de transiciones válidas (D2 / RN-15); lanza `InvalidStateTransitionError` si la transición no es válida
- [x] 4.5 Agregar: `get_panel(tenant_id, filtros: PanelFiltrosSchema) → list[ComunicacionResponseSchema]`

## 5. Abstracción de envío y Worker

- [x] 5.1 Crear `backend/workers/__init__.py` y `backend/workers/email_sender.py`: protocolo `IEmailSender` con `send(destinatario: str, asunto: str, cuerpo: str) → None`; implementación `N8NEmailSender` (POST a webhook N8N via HTTPX async)
- [x] 5.2 Crear `backend/workers/comunicaciones_worker.py`: loop async con `SELECT FOR UPDATE SKIP LOCKED` sobre mensajes en `Enviando`; llama a `IEmailSender.send`; registra `Enviado` o incrementa `intentos`; lanza `Fallido` si `intentos >= MAX_RETRIES`
- [x] 5.3 Agregar recovery en worker: al iniciar cada ciclo, detecta mensajes en `Enviando` con `updated_at > 10 min` y `intentos < MAX_RETRIES` → resetea a `Pendiente`; los que superan `MAX_RETRIES` → `Fallido`
- [x] 5.4 Agregar audit en worker: por cada `Enviado`, llama a `AuditLogService.registrar(accion=COMUNICACION_ENVIAR, entidad_id=comunicacion.id, tenant_id=..., actor_id="worker", extra={"destinatario_hash": sha256(destinatario)})`

## 6. Router y registro en app

- [x] 6.1 Crear `backend/app/api/v1/routers/comunicaciones.py`: `POST /preview` (require `comunicacion:enviar`), `POST /` (require `comunicacion:enviar`)
- [x] 6.2 Agregar al router: `GET /` con `PanelFiltrosSchema` como query params (require `comunicacion:enviar`), `PUT /lotes/{lote_id}/aprobar` y `PUT /{id}/aprobar`, `PUT /{id}/cancelar` (los tres require `comunicacion:aprobar`)
- [x] 6.3 Registrar router en `backend/app/main.py` con prefix `/api/v1/comunicaciones`
- [x] 6.4 Registrar worker como background task en `main.py` (startup event); asegurar que el ciclo sea no-bloqueante (asyncio.create_task)

## 7. Tests Service (Strict TDD)

- [x] 7.1 RED→GREEN: `test_preview_variables_sustituidas` — preview de un alumno con todas las variables resueltas
- [x] 7.2 RED→GREEN: `test_preview_variable_invalida_retorna_422` — variable desconocida en plantilla
- [x] 7.3 RED→GREEN+TRIANGULATE: `test_encolar_lote_crea_N_comunicaciones` (N=3) y `test_encolar_lote_mismo_lote_id` — mismo UUID para todo el lote
- [x] 7.4 RED→GREEN+TRIANGULATE: `test_maquina_estados_transiciones_validas` (Pendiente→Cancelado, Enviando→Enviado, Enviando→Fallido) y `test_maquina_estados_transicion_invalida` (Enviado→Cancelado lanza error)
- [x] 7.5 RED→GREEN+TRIANGULATE: `test_aprobar_lote_pasa_a_enviando` y `test_cancelar_lote_pasa_a_cancelado`
- [x] 7.6 RED→GREEN: `test_aprobacion_individual_no_afecta_resto_del_lote`

## 8. Tests Router (integración, real DB)

- [x] 8.1 Agregar `_drop_all_clean` a conftest o al archivo de test para evitar ENUM conflict entre archivos
- [x] 8.2 RED→GREEN: `test_preview_requiere_permiso_comunicacion_enviar` — 403 sin permiso, 200 con permiso
- [x] 8.3 RED→GREEN: `test_encolar_retorna_lote_id` y `test_encolar_pendiente_sin_aprobar` — los mensajes quedan en Pendiente
- [x] 8.4 RED→GREEN: `test_aprobar_lote_403_sin_permiso` y `test_aprobar_lote_pasa_a_enviando`
- [x] 8.5 RED→GREEN: `test_panel_filtro_por_estado` y `test_panel_filtro_por_lote`

## 9. Tests Worker (integración, real DB)

- [x] 9.1 RED→GREEN: `test_worker_procesa_enviando_exitoso` — mock de `IEmailSender`, mensaje pasa a `Enviado`, `enviado_at` seteado
- [x] 9.2 RED→GREEN+TRIANGULATE: `test_worker_fallo_incrementa_intentos` y `test_worker_3_fallos_marca_fallido`
- [x] 9.3 RED→GREEN: `test_worker_recovery_mensaje_bloqueado` — mensaje en `Enviando` con `updated_at` viejo vuelve a `Pendiente`
- [x] 9.4 RED→GREEN: `test_worker_audit_generado_en_envio_exitoso`
- [x] 9.5 RED→GREEN: `test_worker_skip_locked_no_duplica` — dos coroutines concurrentes no procesan el mismo mensaje
