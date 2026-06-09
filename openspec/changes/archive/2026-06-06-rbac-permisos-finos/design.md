## Context

C-03 entregó autenticación (JWT + 2FA + refresh rotation). El sistema puede identificar quién es el usuario pero no puede decidir qué puede hacer. Todos los changes desde C-05 en adelante necesitan un guard `require_permission` en sus routers. C-04 cierra esa brecha: modela roles y permisos como datos administrables, resuelve permisos server-side en cada request y expone un guard idiomático de FastAPI.

Stack existente relevante: FastAPI async, SQLAlchemy 2.0 async, Pydantic v2, PostgreSQL, Alembic. El `get_current_user` Dependency ya existe en `core/dependencies.py` desde C-03.

## Goals / Non-Goals

**Goals:**
- Tablas `Rol`, `Permiso`, `RolPermiso` como catálogo administrable por tenant.
- Seed de 7 roles del dominio + matriz base de `03_actores_y_roles.md §3.3`.
- FastAPI Dependency `require_permission("modulo:accion")` — fail-closed (sin permiso → 403).
- Resolución de permisos efectivos server-side por request: unión de roles vigentes, acotada por tenant.
- API CRUD de catálogo (solo ADMIN) para que cada tenant pueda personalizar sus roles.
- Migración Alembic `003_rbac.py` con estructura + seed idempotente.

**Non-Goals:**
- Vigencia por comisión/materia (eso es C-07 — Asignaciones).
- Caché de permisos en Redis (no en stack; resolver por request es suficiente a esta escala).
- Frontend de gestión de roles (C-23).
- Impersonación (C-03 la define; C-05 la audita; este change solo reconoce el permiso `impersonacion:usar`).
- Permisos dinámicos por tenant distintos de los del seed (se puede hacer desde la API de catálogo, no es lógica de C-04).

## Decisions

### D-01: Catálogo en base de datos, no hardcodeado

**Decisión**: `Permiso` es una tabla global (system-wide, sin tenant_id). `Rol` es per-tenant (con `tenant_id`). `RolPermiso` vincula Rol → Permiso.

**Alternativas consideradas**:
- Enums en código: rápido de implementar, imposible de extender sin deploy; roto para multi-tenant personalizable.
- Todo per-tenant (incluyendo Permiso): duplica el catálogo de permisos en cada tenant; la lógica del guard tendría que resolver "¿qué string de permiso buscar?" desde la base, no desde el código — innecesariamente complejo.

**Rationale**: Los strings de permiso (`calificaciones:importar`, `liquidaciones:cerrar`) son el vocabulario del sistema, definidos por el producto. Los roles y qué permisos tienen son configuración per-tenant. Esta separación es estándar en RBAC administrable.

### D-02: Resolución per-request, sin caché en JWT ni Redis

**Decisión**: En cada request autenticado, `require_permission` lanza una query que une `Asignacion` (vigentes) → `Rol` → `RolPermiso` → `Permiso` y verifica si el permiso requerido está en el resultado. El JWT lleva solo `user_id` y `tenant_id` (sin permisos embebidos).

**Alternativas consideradas**:
- Permisos en el JWT: tokens con vida de 15 min podrían tener permisos desactualizados hasta que expiren; si un ADMIN revoca un rol, el usuario sigue teniendo acceso hasta el próximo refresh.
- Redis: añade infraestructura no prevista en el stack; introduce complejidad de invalidación.

**Rationale**: A la escala actual (institución académica, no SaaS de millones de usuarios), el costo de la query adicional por request es despreciable frente al riesgo de permisos stale. Redis se puede agregar en el futuro si los benchmarks lo justifican.

### D-03: `require_permission` como FastAPI `Depends`, no como decorador ni middleware

**Decisión**: 
```python
@router.get("/calificaciones")
async def importar(
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
):
```

**Alternativas consideradas**:
- Middleware: no puede acceder al string de permiso específico del endpoint; requeriría un registro global de rutas → acoplamiento.
- Decorador custom: no es idiomático en FastAPI; rompe el sistema de inyección de dependencias y complica el testing.

**Rationale**: `Depends` es el mecanismo nativo de FastAPI para authorization. Es testeable con `override_dependencies`, composable, y el string de permiso es explícito en la firma del endpoint (legible en code review).

### D-04: Fail-closed — 403, nunca 401 por falta de permiso

**Decisión**: `require_permission` eleva `HTTPException(status_code=403)` cuando el usuario autenticado no tiene el permiso. El 401 lo eleva únicamente `get_current_user` (token inválido/expirado).

**Rationale**: Semántica HTTP correcta. 401 = "no sé quién sos". 403 = "sé quién sos, no podés hacer esto". Mezclarlos confunde al cliente y potencialmente filtra información ("¿el recurso existe?").

### D-05: Semántica `(propio)` resuelta en la capa de Service, no en el guard

**Decisión**: El guard `require_permission` solo verifica si el usuario tiene el permiso (e.g., `calificaciones:importar`). El filtro `(propio)` — "solo sus propias comisiones" — lo aplica el Service al consultar el repositorio (filtrando por asignación del usuario).

**Rationale**: `(propio)` es lógica de negocio contextual (depende del recurso específico). El guard es transversal y no tiene acceso al contexto del recurso en el momento en que evalúa el permiso. La separación es limpia: el guard abre o cierra la puerta; el service filtra lo que puede ver.

### D-06: Seed idempotente en migración Alembic

**Decisión**: La migración `003_rbac.py` usa `INSERT ... ON CONFLICT DO NOTHING` para insertar el catálogo de `Permiso` y los 7 roles base con sus RolPermiso. Para crear los roles por tenant, itera los tenants existentes.

**Rationale**: Las migraciones deben ser re-ejecutables sin efectos secundarios. `ON CONFLICT DO NOTHING` garantiza que re-ejecutar la migración en un entorno ya migrado no rompe nada.

## Risks / Trade-offs

- **[Riesgo] Permisos desactualizados dentro de la ventana del access token (15 min)**: Si se revoca un rol, el usuario puede seguir ejecutando acciones permisadas por 15 min hasta que el token expire. → **Mitigación**: es el mismo tradeoff del JWT de C-03 (aceptado); el refresh rotation ya existe. Para revocación urgente existe el logout-all que invalida el refresh token.

- **[Riesgo] Query adicional por request puede degradar latencia**: La resolución per-request agrega un JOIN por endpoint protegido. → **Mitigación**: índice compuesto en `RolPermiso(rol_id, permiso_id)` y en `Asignacion(usuario_id, tenant_id, hasta)`. Si en el futuro hay evidencia de bottleneck, se agrega caché con invalidación explícita.

- **[Trade-off] El seed crea roles "globales" iguales para todos los tenants**: Un tenant nuevo hereda la matriz base. → **Aceptable**: es el punto de partida; el ADMIN del tenant puede personalizar vía la API de catálogo.

## Migration Plan

1. Aplicar migración `003_rbac.py` (crea tablas + seed de Permiso + seed de Rol/RolPermiso por tenant existente).
2. Deploy de la aplicación con `require_permission` disponible (pero todavía sin decorar endpoints de otros módulos — solo el propio router RBAC).
3. Los changes C-05 en adelante agregan `Depends(require_permission(...))` a sus propios routers.
4. **Rollback**: `alembic downgrade -1` borra las tablas. No hay datos de negocio en ellas hasta C-07 (Asignaciones).

## Open Questions

- **OQ-RBAC-1 (baja)**: ¿El rol NEXO recibe permisos propios en el seed o queda vacío hasta que PA-25 se cierre? → Propuesta: seed con permisos mínimos (confirmar avisos, ver auditoría propio) que no bloqueen nada si PA-25 cambia la semántica.
- **OQ-RBAC-2 (baja)**: ¿Los endpoints de catálogo RBAC deben ser paginados desde C-04? → Propuesta: paginación simple (limit/offset) ya que el catálogo de permisos es pequeño (~30 strings).
