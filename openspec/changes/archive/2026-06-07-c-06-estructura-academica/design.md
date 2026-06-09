## Context

C-01 a C-05 establecieron la infraestructura (Docker, FastAPI, SQLAlchemy async), el modelo de tenancy, autenticación JWT+2FA, RBAC con permisos finos y auditoría append-only. El siguiente paso en el camino crítico es introducir las entidades raíz del dominio académico: `Carrera`, `Cohorte` y `Materia`. Sin ellas, los módulos C-07 en adelante no tienen contexto académico al que vincularse.

Las decisiones de modelo de datos PA-01 y PA-07 están cerradas: una sola entidad `Materia` (sin `InstanciaDictado`), y cohortes exclusivas de una carrera (ver `knowledge-base/09_decisiones_y_supuestos.md` D13/D14).

## Goals / Non-Goals

**Goals:**
- Crear los tres modelos con TenantMixin, soft delete y reglas de unicidad
- Exponer ABM REST para cada entidad, accesible solo con `estructura:gestionar` (ADMIN)
- Agregar `estructura:gestionar` al catálogo RBAC y asignarlo al rol ADMIN en el seed
- Migración 005 con todas las tablas, índices y permiso de seed
- Cobertura de tests ≥80% líneas, ≥90% reglas de negocio

**Non-Goals:**
- Vinculación Materia ↔ Carrera (eso es C-07 vía Asignación)
- ABM de padrón o calificaciones (C-09, C-10)
- Frontend de estructura académica (C-24)
- Vistas de consulta para roles no-ADMIN (C-07 las incluye junto con las asignaciones)

## Decisions

### D1: TenantMixin estándar en los tres modelos
Los modelos `Carrera`, `Cohorte` y `Materia` heredan del `TenantMixin` definido en C-02. Esto garantiza que `tenant_id` esté siempre presente, los repositories filtren por tenant por defecto, y ningún query cruce datos entre instituciones.

*Alternativa rechazada*: campo `tenant_id` manual sin mixin — inconsistente con el resto del codebase, duplica código.

### D2: Soft delete via campo `estado` (Activa/Inactiva)
No existe un campo `deleted_at` separado. La desactivación se modela cambiando `estado` a `Inactiva`. Una entidad inactiva:
- Sigue siendo referenciable por FK (histórico intacto)
- No puede ser referenciada por nuevas entidades dependientes (ej.: Cohorte no puede crearse sobre una Carrera inactiva)

*Alternativa rechazada*: `deleted_at` nullable — añade complejidad a las queries sin beneficio adicional para el MVP dado que el patrón de soft delete ya está establecido en C-02.

### D3: Unicidad a nivel base de datos, no solo en aplicación
Los constraints de unicidad (`UNIQUE (tenant_id, codigo)` para Carrera/Materia y `UNIQUE (tenant_id, carrera_id, nombre)` para Cohorte) se implementan en la migración Alembic como índices únicos de PostgreSQL. La capa de aplicación también verifica antes de insertar para dar mensajes de error informativos (HTTP 409 Conflict), pero la DB es la fuente de verdad.

### D4: Permiso `estructura:gestionar` — scope ADMIN
El ABM de estructura académica es exclusivamente administrativo. Solo el rol ADMIN puede crear/modificar/desactivar entidades del catálogo. El permiso se registra en el seed de la migración 005 (ON CONFLICT DO NOTHING, idempotente) y se asigna a ADMIN en todos los tenants existentes.

*Alternativa considerada*: permitir al COORDINADOR crear materias — rechazada porque la estructura del catálogo académico es configuración de instancia, no operativa docente. Un tenant con múltiples coordinadores podría crear fragmentación si cada uno puede alterar el catálogo.

### D5: Migración 005 — numeración secuencial
La migración C-06 recibe el número `005` dado que la `004` fue utilizada por C-05 (audit_log). Nombre de archivo: `005_estructura_academica.py`. La cadena Alembic (`down_revision`) apunta a `004_audit_log`.

### D6: Estructura de carpetas — módulo `admin`
Los routers de ABM van bajo `backend/app/api/v1/routers/admin/` para distinguirlos de los endpoints operativos (que vendrán en módulos posteriores). El router admin ya existe como directorio en la arquitectura limpia definida en C-01.

## Risks / Trade-offs

- **Migración 004 de nombre fechado**: la migración de audit_log tiene el prefijo `20260607_0001_` que difiere del patrón simple `005_`. Alembic solo lee `down_revision`, no el nombre de archivo, así que no hay problema funcional. La migración 005 puede usar el nombre corto normalizado.
- **Seed de permiso en dos migraciones distintas**: `impersonacion:usar` fue sembrado en 004; `estructura:gestionar` va en 005. Ambos usan ON CONFLICT DO NOTHING — no hay riesgo de duplicación si una migración se re-aplica.
- **ABM sin paginación cursor en MVP**: los endpoints listan con limit/offset estándar. En tenants con catálogos muy grandes esto puede ser lento, pero para la fase MVP (decenas de materias por tenant) es aceptable.

## Migration Plan

1. Ejecutar `alembic upgrade head` en el entorno de dev/test tras implementar 005.
2. Rollback: `alembic downgrade -1` elimina las tres tablas y el permiso de seed (no cascade porque no existen FKs hacia estas tablas todavía — C-07 no está implementado).
3. En producción: aplicar 005 antes de deployar el código (tabla vacía, sin datos previos que migrar).
