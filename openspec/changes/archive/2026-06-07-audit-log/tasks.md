# Tasks: audit-log (C-05)

## Skills requeridas
- `fastapi-python` — routers, dependencies, schemas Pydantic
- `sqlalchemy-postgres` — modelo AuditLog, migración 004
- `python-testing` — TDD estricto, tests con DB real

## Constraint reminder
- **Governance CRÍTICO** — requiere aprobación humana explícita antes de implementar.
- Tests sin mocks de DB (fixture `migrated_session` con Alembic real).
- `audit()` es un helper — no decorator, no context manager.
- `get_current_user` no cambia su firma ni comportamiento.
- Migración `004` (no 003 — ya consumida por C-04).

---

## Tarea 1: Modelo `AuditLog`

- [x] Crear `backend/app/models/audit_log.py` con el modelo `AuditLog`:
  - Campos: `id` (UUID PK), `tenant_id` (UUID FK, NOT NULL), `actor_id` (UUID FK, NOT NULL), `impersonado_id` (UUID FK, nullable), `materia_id` (UUID FK, nullable), `accion` (VARCHAR 100, NOT NULL), `detalle` (JSONB, nullable), `filas_afectadas` (Integer default 0), `ip` (VARCHAR 45, nullable), `user_agent` (Text, nullable), `fecha_hora` (TIMESTAMPTZ, server_default=func.now())
  - Índice compuesto `(tenant_id, fecha_hora)`
  - Sin `TenantMixin` (no soft-delete, no updated_at) — clase standalone que hereda de `Base`
  - `__tablename__ = "audit_log"`
- [x] Registrar `AuditLog` en `backend/app/models/__init__.py`

## Tarea 2: Migración `004_audit_log`

- [x] Crear `backend/alembic/versions/004_audit_log.py`:
  - `CREATE TABLE audit_log` con todos sus campos e índices (incluyendo índice compuesto `(tenant_id, fecha_hora)`)
  - `CREATE OR REPLACE FUNCTION fn_audit_log_immutable()` que hace `RAISE EXCEPTION`
  - `CREATE TRIGGER tg_audit_log_no_update BEFORE UPDATE ON audit_log FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable()`
  - `CREATE TRIGGER tg_audit_log_no_delete BEFORE DELETE ON audit_log FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable()`
  - `INSERT INTO permisos (nombre) VALUES ('impersonacion:usar') ON CONFLICT DO NOTHING`
  - Seed: asignar `impersonacion:usar` al rol ADMIN de todos los tenants existentes (`ON CONFLICT DO NOTHING`)
  - Downgrade: elimina triggers, función y tabla en orden correcto

## Tarea 3: `AuditRepository`

- [x] Crear `backend/app/repositories/audit_repo.py`:
  - Clase `AuditRepository(session: AsyncSession)` — sin `tenant_id` en constructor (el audit es cross-tenant por diseño de escritura)
  - Único método: `async def create(actor_id, tenant_id, accion, *, detalle=None, filas_afectadas=0, materia_id=None, impersonado_id=None, ip=None, user_agent=None) -> AuditLog`
  - Sin `update`, `delete`, `soft_delete`, `get_by_id` (se agregan en C-19 cuando se necesiten)

## Tarea 4: Helper `audit()`

- [x] Crear `backend/app/core/audit.py`:
  - Función `async def audit(session: AsyncSession, *, actor_id: UUID, tenant_id: UUID, accion: str, detalle: dict | None = None, filas_afectadas: int = 0, materia_id: UUID | None = None, impersonado_id: UUID | None = None, ip: str | None = None, user_agent: str | None = None) -> None`
  - Usa `AuditRepository` internamente
  - No hace commit — agrega al session y listo
  - Propaga excepciones (no captura silenciosamente)

## Tarea 5: `ImpersonationContext` y dependency

- [x] Agregar dataclass `ImpersonationContext` en `backend/app/core/dependencies.py` (o nuevo `backend/app/core/impersonation.py`):
  ```python
  @dataclass
  class ImpersonationContext:
      actor: Usuario
      impersonated: Usuario | None = None
      
      @property
      def is_impersonating(self) -> bool: ...
      
      @property
      def impersonado_id(self) -> UUID | None: ...
  ```
- [x] Agregar `async def get_impersonation_context(...)` como FastAPI Dependency:
  - Llama `get_current_user` internamente para obtener el actor
  - Lee claim `impersonated_id` del payload del JWT (sin re-verificar — `get_current_user` ya lo verificó)
  - Si `impersonated_id` presente: carga `Usuario` por PK con el mismo `session`; si no existe → HTTP 403
  - Retorna `ImpersonationContext(actor=..., impersonated=...)`
  - `get_current_user` NO cambia — mantiene compatibilidad

## Tarea 6: Schemas Pydantic para impersonación

- [x] Crear schemas en `backend/app/schemas/impersonacion.py` (o dentro de `auth.py` si son cortos):
  - `ImpersonarResponse`: simplemente reutilizar `TokenResponse` de auth (mismo shape)
  - No se requieren schemas de input (solo path param `target_id: UUID`)
  - Todos los schemas con `extra='forbid'`

## Tarea 7: Endpoints de impersonación en `auth.py`

- [x] Agregar en `backend/app/api/v1/routers/auth.py`:
  - `POST /impersonar/{target_id}`:
    - `require_permission("impersonacion:usar")`
    - Validar que `target_id != current_user.id` (HTTP 422)
    - Cargar usuario destino del mismo tenant (HTTP 404 si no existe)
    - `create_access_token(sub=actor.id, tenant_id=actor.tenant_id, roles=..., impersonated_id=target_id)`
    - `await audit(session, actor_id=actor.id, tenant_id=actor.tenant_id, accion="IMPERSONACION_INICIAR", detalle={"impersonado_id": str(target_id)})`
    - Retornar `TokenResponse(access_token=..., token_type="bearer")`
    - No emitir refresh token nuevo
  - `POST /impersonar/finalizar`:
    - Solo requiere `get_current_user`
    - Lee `impersonated_id` del JWT si existe
    - Genera token limpio sin ese claim
    - `await audit(session, ..., accion="IMPERSONACION_FINALIZAR", detalle={"impersonado_id": str(ctx.impersonado_id)} if ctx.impersonado_id else None)`
    - Retornar `TokenResponse`

## Tarea 8: Tests — modelo, migración y trigger

- [x] `backend/tests/test_audit_model.py`:
  - `test_audit_log_insert_persiste` — insertar vía `audit()` y verificar que la fila existe
  - `test_audit_log_trigger_update_bloqueado` — ejecutar SQL UPDATE directo y verificar que lanza excepción con mensaje "immutable"
  - `test_audit_log_trigger_delete_bloqueado` — ejecutar SQL DELETE directo y verificar que lanza excepción con mensaje "immutable"

## Tarea 9: Tests — AuditRepository y helper `audit()`

- [x] `backend/tests/test_audit_repository.py`:
  - `test_audit_repo_create_persiste` — create retorna AuditLog con id, fecha_hora, todos los campos
  - `test_audit_repo_no_update` — verificar que `AuditRepository` no tiene método `update`
  - `test_audit_repo_no_delete` — verificar que `AuditRepository` no tiene método `delete`
- [x] `backend/tests/test_audit_helper.py`:
  - `test_audit_helper_registra_campos_completos` — verificar todos los campos en la fila insertada
  - `test_audit_helper_registra_con_impersonado` — verificar que `impersonado_id` queda en la fila
  - `test_audit_helper_sin_commit_no_persiste` — helper sin commit posterior → rollback → fila no existe

## Tarea 10: Tests — ImpersonationContext

- [x] `backend/tests/test_impersonation_context.py`:
  - `test_get_impersonation_context_sin_impersonacion` — token normal → `impersonated = None`
  - `test_get_impersonation_context_con_impersonacion` — token con `impersonated_id` → `impersonated` cargado
  - `test_get_current_user_no_cambia_con_impersonacion` — `get_current_user` retorna actor, no impersonado

## Tarea 11: Tests — endpoints de impersonación

- [x] `backend/tests/test_impersonacion_router.py`:
  - `test_impersonar_exitoso_retorna_token_con_claim` — ADMIN impersona usuario del mismo tenant → `access_token` contiene `impersonated_id`
  - `test_impersonar_sin_permiso_retorna_403` — usuario sin `impersonacion:usar` → 403
  - `test_impersonar_otro_tenant_retorna_404` — target de otro tenant → 404
  - `test_impersonar_usuario_inexistente_retorna_404` — UUID no existente → 404
  - `test_impersonar_self_retorna_422` — `target_id = actor.id` → 422
  - `test_impersonar_registra_audit_iniciar` — audit_log tiene fila `IMPERSONACION_INICIAR` con `actor_id` y `detalle`
  - `test_finalizar_retorna_token_limpio` — token sin `impersonated_id`
  - `test_finalizar_registra_audit_finalizar` — audit_log tiene fila `IMPERSONACION_FINALIZAR`
  - `test_finalizar_sin_impersonacion_activa_es_noop` — token regular → 200, token limpio

## Tarea 12: Verificar cobertura

- [x] Ejecutar `pytest --cov=app --cov-report=term-missing` en Docker
- [x] Confirmar ≥80% líneas globales y ≥90% en módulos de C-05 (`audit_log.py`, `audit_repo.py`, `audit.py`, `impersonacion.*`)
- [x] Todos los tests verdes (0 fallos)
