## Context

C-04 entregó el guard RBAC. C-05 agrega la capa de trazabilidad obligatoria: la tabla `AuditLog` (E-AUD) que registra toda acción significativa, y el mecanismo de impersonación. Sin esto ningún módulo posterior puede cumplir el contrato "todo audita" del producto.

**Constraints**: PostgreSQL async (asyncpg), stack existente FastAPI/SQLAlchemy 2.0 async, migración 004 (003 ya consumida por C-04), sin romper la API de auth actual.

## Goals / Non-Goals

**Goals:**
- Tabla `audit_log` append-only con enforcement dual (app + DB).
- Helper `audit()` callable desde cualquier Service.
- Impersonación: endpoints, JWT con claim `impersonated_id`, `ImpersonationContext`, audit de inicio/fin.
- Migración 004 con trigger inmutabilidad y seed de `impersonacion:usar`.

**Non-Goals:**
- Panel de consulta del audit log (C-19).
- Búsqueda, filtros ni paginación del log (C-05 solo escribe).
- Rotación de registros viejos del log (decisión operacional futura).
- Impersonación cross-tenant.

## Decisions

### D-01: Append-only a dos niveles

**Problema**: la inmutabilidad del log es un requisito de seguridad, no una convención de código.

**Decisión**: aplicar a dos niveles independientes.

*App level*: `AuditRepository` expone solo `create`. Sin métodos `update`, `delete` ni endpoints de mutación. Si alguien intenta usar el ORM para mutar un `AuditLog`, no hay método disponible.

*DB level*: trigger PostgreSQL `audit_log_immutable()` que hace `RAISE EXCEPTION` en `BEFORE UPDATE` y `BEFORE DELETE`. Se prefiere trigger sobre `RULE` porque el trigger falla ruidosamente (excepción visible en tests), mientras que una `RULE` con `INSTEAD NOTHING` falla silenciosamente.

```sql
CREATE OR REPLACE FUNCTION fn_audit_log_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is immutable — no updates or deletes allowed';
END $$;

CREATE TRIGGER tg_audit_log_no_update
  BEFORE UPDATE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable();

CREATE TRIGGER tg_audit_log_no_delete
  BEFORE DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION fn_audit_log_immutable();
```

**Alternativa descartada**: solo app-level (un bug o un acceso directo a la DB rompe la garantía).

### D-02: Helper `audit()` como función async, no decorator

**Problema**: un decorator invisibiliza el audit en el flujo de código y complica el testing.

**Decisión**: función async `audit(session, *, actor_id, tenant_id, accion, ...)` llamada explícitamente desde Services. Ventajas: el código que audita es visible y legible; fácil de mockear/interceptar en tests; los parámetros son validados estáticamente.

```python
async def audit(
    session: AsyncSession,
    *,
    actor_id: UUID,
    tenant_id: UUID,
    accion: str,            # ej: "CALIFICACIONES_IMPORTAR"
    detalle: dict | None = None,
    filas_afectadas: int = 0,
    materia_id: UUID | None = None,
    impersonado_id: UUID | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
) -> None
```

El helper crea un `AuditLog` y lo agrega al session (no hace commit — el caller lo controla).

**Alternativa descartada**: decorator sobre endpoint (rompe la separación router/service) o context manager (complejidad innecesaria para C-05).

### D-03: ImpersonationContext como dependency separada

**Problema**: `get_current_user` retorna el usuario real. Los endpoints que soportan impersonación necesitan saber quién es el actor real y quién el usuario impersonado.

**Decisión**: no modificar la firma de `get_current_user` (que mantiene compatibilidad con C-03). Agregar `get_impersonation_context` como dependency opcional:

```python
@dataclass
class ImpersonationContext:
    actor: Usuario           # siempre el usuario real autenticado
    impersonated: Usuario | None = None

    @property
    def is_impersonating(self) -> bool:
        return self.impersonated is not None

    @property
    def impersonado_id(self) -> UUID | None:
        return self.impersonated.id if self.impersonated else None
```

`get_current_user` no cambia: retorna el usuario autenticado desde el JWT (sub = real user). El JWT de impersonación lleva el claim `impersonated_id`; `get_impersonation_context` lo lee, carga el usuario impersonado y retorna el contexto completo.

**Alternativa descartada**: sobrecargar `get_current_user` con lógica de impersonación (violaría single responsibility y requeriría cambios en todos los routers de C-03).

### D-04: JWT de impersonación — claim adicional, sin refresh token propio

**Decisión**: `POST /auth/impersonar/{target_id}` genera un nuevo access token con los mismos claims que el actual más `impersonated_id: UUID`. No se emite refresh token nuevo para impersonación — la sesión impersonada dura hasta que el access token expire (15 min) o hasta que el usuario llame `POST /auth/impersonar/finalizar` (que emite un token limpio sin `impersonated_id`).

Beneficios: sin estado server-side, sin tabla de sesiones activas, expiración automática. El refresh token original del actor sigue funcionando para renovar la sesión real.

**Alternativa descartada**: tabla server-side de sesiones de impersonación activas (complejidad innecesaria cuando el JWT ya lleva el estado de forma segura y firmada).

### D-05: Numeración de migración

C-04 consumió la migración `003`. Esta migración debe ser `004_audit_log`. El CHANGES.md tiene un typo con "Migración 003" que se ignora — la migración real usa el número libre más bajo disponible en Alembic.

### D-06: Sin tenant_id en AuditLog índice cruzado — solo FK

El `AuditLog` lleva `tenant_id` como columna (multi-tenant estándar), pero el log tiene su propio índice compuesto `(tenant_id, fecha_hora)` para consultas temporales por tenant. No se agrega `materia_id` como índice independiente en C-05; C-19 añadirá los índices que necesite la capa de reporting.

## Risks / Trade-offs

| Riesgo | Mitigación |
|--------|------------|
| El trigger bloquea bulk operations legítimas (ej: migrations) | El trigger solo protege UPDATE y DELETE, no INSERT. Migrations que necesiten corrección del log deben hacerse con `DROP TRIGGER` explícito + `CREATE TRIGGER` post-fix. |
| ImpersonationContext carga el usuario impersonado en cada request autenticado con `impersonated_id` | La carga es una query por PK (indexed), O(1). Impacto despreciable. |
| El JWT de impersonación no tiene revocación inmediata (expira a los 15 min) | Aceptable para el caso de uso (soporte/diagnóstico). Una revocación explícita requeriría una blocklist de JTIs — out of scope en C-05. |
| `audit()` no hace commit — si el caller olvida el commit, la acción no queda registrada | Documentado. El patrón estándar es: service llama `audit()` + `session.commit()` en el router. |

## Migration Plan

1. `alembic upgrade head` aplica `004_audit_log`:
   - Crea tabla `audit_log` con índices.
   - Crea función `fn_audit_log_immutable` y los dos triggers.
   - Inserta permiso `impersonacion:usar` en la tabla `permisos` (`ON CONFLICT DO NOTHING`).
   - Asigna `impersonacion:usar` al rol ADMIN en todos los tenants existentes (`ON CONFLICT DO NOTHING`).
2. Deploy de la aplicación (sin downtime — solo agrega endpoints y tabla nueva).
3. Rollback: `alembic downgrade -1` elimina los triggers, la función y la tabla. Sin pérdida de datos de negocio (la tabla es nueva).

## Open Questions

| ID | Pregunta | Impacto |
|----|----------|---------|
| OQ-AUD-1 | ¿Los roles COORDINADOR y FINANZAS necesitan `auditoria:ver` en el seed de C-05? La KB §3.3 indica que sí, pero el permiso se ejercerá en C-19. | Bajo — se puede seedear el permiso ahora y exponerlo en C-19. |
| OQ-AUD-2 | ¿El helper `audit()` debe continuar silenciosamente si falla (ej: DB no disponible) o debe propagar la excepción? | Si propaga: una falla de auditoría bloquea la acción del usuario. Si ignora: el log puede quedar incompleto. Decisión conservadora por defecto: propaga (fail loud). Puede revisarse si genera problemas operacionales. |
