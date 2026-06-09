## Context

El sistema tiene auth, RBAC, audit log y multi-tenancy operativos (C-02 a C-05). Existe la entidad conceptual `Aviso` y `AcknowledgmentAviso` en la KB (E13), la funcionalidad F3.5 y el flujo FL-09, pero no hay ninguna tabla ni endpoint implementado. El módulo es transversal a todos los roles: COORDINADOR/ADMIN publican; todos los roles autenticados consumen (filtrado por scope).

## Goals / Non-Goals

**Goals:**
- Modelos SQLAlchemy `Aviso` + `AcknowledgmentAviso` con todos los atributos de E13.
- Migración Alembic `aviso` + `acknowledgment_aviso`.
- Repositorios con filtrado row-level por tenant + lógica de scope (Global/PorMateria/PorCohorte/PorRol).
- Service que aplica RN-18 (ventana de vigencia), RN-19 (scope por rol/cohorte/materia) y RN-20 (visualización combinada).
- Endpoints REST: feed del usuario, ABM restringido a `avisos:publicar`, ack individual, contadores.
- Semilla de permisos `avisos:publicar` en la migración.
- Suite de tests con cobertura de filtrado por scope, ventana de vigencia y ack.

**Non-Goals:**
- No implementa notificaciones push ni emails de alerta por aviso nuevo (posible C-20).
- No implementa ordenamiento dinámico por el usuario — el campo `orden` es controlado por el publicador.
- No implementa archivar/exportar histórico de avisos (fuera de MVP).
- No implementa avisos con adjuntos (archivos).

## Decisions

### D1 — Filtrado de feed en el repositorio, no en el servicio
La query de feed (`GET /api/avisos/`) aplica todos los filtros (tenant_id, activo, ventana de vigencia, alcance/rol/cohorte/materia) directamente en SQL a través del repositorio. El service no itera en memoria.

**Razón**: el feed es consultado con frecuencia; el filtrado en SQL aprovecha índices y evita traer filas innecesarias. Con decenas de avisos activos por tenant, el costo es mínimo; a escala sigue siendo correcto.

**Alternativa descartada**: filtrar en el service tras cargar todos los avisos activos del tenant. Correcto funcionalmente, ineficiente y viola el patrón del proyecto (lógica de filtro = responsabilidad del repositorio).

### D2 — Contadores de ack derivados (no desnormalizados)
`GET /api/avisos/{id}/acks` retorna `total_destinatarios_estimados` (basado en roles/cohorte en el momento de la consulta) y `total_confirmados` (COUNT de `AcknowledgmentAviso`). Ningún contador se almacena en `Aviso`.

**Razón**: E13 lo exige explícitamente ("contadores derivados de AcknowledgmentAviso; no se almacenan como campos denormalizados"). Evita problemas de consistencia eventual.

### D3 — Alcance PorRol como filtro AND con el JWT del usuario
Para `alcance = PorRol`, el feed filtra `rol_destino = rol_del_usuario_en_la_sesion`. El rol se extrae del JWT; el repositorio recibe los roles activos del usuario como parámetro.

**Razón**: consistencia con la regla de oro de identidad desde la sesión. El endpoint no acepta `rol` como parámetro de query.

### D4 — Ack idempotente y con unique constraint en BD
`POST /api/avisos/{id}/ack` es idempotente: si ya existe un `AcknowledgmentAviso` para `(aviso_id, usuario_id)`, responde 200 sin error. El unique constraint `(aviso_id, usuario_id)` en la tabla previene duplicados a nivel de BD.

**Razón**: el cliente (frontend) puede llamar ack múltiples veces sin efectos secundarios. El constraint es la red de seguridad.

### D5 — Semilla de permisos en la misma migración Alembic
Los permisos `avisos:publicar` se insertan en `0NN_aviso.py` siguiendo el patrón de C-04 y C-12. El permiso `avisos:ver` es implícito para todos los roles autenticados (no requiere entrada en la tabla de permisos).

**Razón**: uniformidad con el patrón ya establecido en el proyecto.

### D6 — Soft delete en Aviso
`DELETE /api/avisos/{id}` hace soft delete (`activo = False` + `deleted_at`). Los acks existentes se conservan para auditoría.

**Razón**: regla dura del proyecto (punto 13). Un aviso eliminado no debe mostrarse en el feed pero sus confirmaciones deben auditarse.

### D7 — Índices para el feed
Índice compuesto `(tenant_id, activo, inicio_en, fin_en)` en `aviso`. Índice `(aviso_id, usuario_id)` en `acknowledgment_aviso` (también el unique constraint). Suficiente para los queries del feed y los contadores.

## Risks / Trade-offs

- **[Risk] Alcance PorRol con múltiples asignaciones activas** → Un usuario puede tener N asignaciones con N roles distintos. El feed debe mostrar avisos dirigidos a *cualquiera* de sus roles activos. La query usa `rol_destino IN (<roles_del_usuario>)`. Mitigation: el service extrae todos los roles vigentes del usuario desde sus asignaciones antes de llamar al repositorio.
- **[Risk] Ventana de vigencia con timezone** → `inicio_en` / `fin_en` se almacenan en UTC. El frontend debe mostrar en zona local del usuario. Mitigation: todos los timestamps en el sistema son UTC; el cliente hace la conversión.
- **[Trade-off] No cache del feed** → El feed se recalcula en cada request. Aceptado para el MVP: la tabla de avisos es pequeña y los índices son suficientes.
- **[Risk] Contadores de `total_destinatarios_estimados` imprecisos** → El alcance PorCohorte/PorRol puede cambiar (nuevos alumnos, nuevas asignaciones). El contador es una estimación en tiempo real, no un valor fijo. Documentado como "estimado" en la respuesta.

## Migration Plan

1. Migración `0NN_aviso.py`:
   - Crea ENUMs `aviso_alcance`, `aviso_severidad`.
   - Crea tabla `aviso` con índice `(tenant_id, activo, inicio_en, fin_en)`.
   - Crea tabla `acknowledgment_aviso` con unique constraint `(aviso_id, usuario_id)` e índice compuesto.
   - Inserta permiso semilla `avisos:publicar`.
2. No hay rollback de datos — `alembic downgrade -1` elimina las tablas y los permisos semilla.
3. Sin dependencias de datos previos (el módulo es nuevo).

## Open Questions

- OQ-1: ¿El ALUMNO tiene rol en `Asignacion`? Revisar si los alumnos tienen asignaciones o solo `EntradaPadron`. Si no tienen asignaciones, el filtro de rol para alumnos debe resolverse por su presencia en padrones activos de una cohorte. **Impacto en D3**: ajustar la lógica de extracción de roles si el ALUMNO no tiene Asignacion.
- OQ-2: ¿`rol_destino = null` significa "todos los roles" o "solo roles sin contexto"? Según la KB, `null = todos`; confirmar que el feed incluye avisos con `rol_destino IS NULL` para cualquier usuario autenticado.
