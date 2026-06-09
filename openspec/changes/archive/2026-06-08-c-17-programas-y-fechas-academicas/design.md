## Context

La plataforma ya tiene la estructura académica base operativa (C-06): carreras, cohortes, materias y asignaciones docentes. El siguiente paso es agregar los dos sub-módulos restantes de la Épica 5 que no requieren integración con Moodle: los programas de materias y el calendario de fechas evaluativas. Ambos son entidades simples con aislamiento multi-tenant y operaciones CRUD estándar, siguiendo la arquitectura ya establecida en el proyecto.

El change es de Governance BAJO. No toca autenticación, liquidaciones ni datos sensibles (PII). No hay integración con servicios externos: la `referencia_archivo` de `ProgramaMateria` es un texto opaco — el cliente es responsable de la URL/key real del servicio de almacenamiento.

## Goals / Non-Goals

**Goals:**
- Implementar los modelos `ProgramaMateria` y `FechaAcademica` con aislamiento de tenant, soft delete y UUID como PK.
- Exponer `/api/programas` para asociar/recuperar programas de materias (permiso `estructura:gestionar`).
- Exponer `/api/fechas-academicas` con CRUD completo y endpoint de generación de fragmento para LMS.
- Migración Alembic única con ambas tablas.
- Tests con cobertura ≥80% líneas, ≥90% reglas de negocio; aislamiento de tenant verificado.

**Non-Goals:**
- Integración real con un servicio de almacenamiento de archivos (S3, GCS, etc.) — la referencia es opaca.
- Frontend (pertenece al change C-21/C-22 o posteriores).
- Lógica de evaluación de resultados ni relación con `Evaluacion`/`ResultadoEvaluacion` (E14) — esas entidades pertenecen al módulo de coloquios.
- Notificaciones automáticas al LMS al publicar fechas.

## Decisions

### D1 — `referencia_archivo` como texto opaco

**Decisión**: `ProgramaMateria.referencia_archivo` es un campo `TEXT` sin lógica de validación de formato. El endpoint recibe el valor ya resuelto por el cliente (URL pre-firmada, object key, etc.).

**Alternativa considerada**: recibir el archivo binario en el endpoint y delegar el upload al backend.

**Razón del rechazo**: introduce dependencia a un servicio de storage en un change de governance BAJO. La integración real se puede agregar más adelante sin cambiar el contrato del modelo. El campo ya está definido así en la KB (E16).

---

### D2 — Un único registro `ProgramaMateria` activo por (tenant, materia, carrera, cohorte)

**Decisión**: el par `(tenant_id, materia_id, carrera_id, cohorte_id)` lleva un índice UNIQUE sobre registros no eliminados (soft delete). Subir un nuevo programa para la misma combinación crea un registro nuevo y hace soft delete del anterior automáticamente (upsert lógico).

**Alternativa considerada**: permitir múltiples versiones históricas activas simultáneamente.

**Razón del rechazo**: la KB (E16) no define versionado de programas. La semántica esperada es "el programa vigente" — histórico de versiones queda para una evolución futura si se requiere.

---

### D3 — `FechaAcademica.numero` + tipo define la instancia

**Decisión**: la combinación `(tenant_id, materia_id, cohorte_id, tipo, numero)` identifica una instancia evaluativa de forma unívoca (índice UNIQUE sobre registros activos). El campo `periodo` es informativo (ej: "2026-1"), no forma parte de la clave de unicidad.

**Razón**: el dominio habla de "1er parcial", "2do parcial" dentro de un período. Si en el mismo período hubiera dos instancias numeradas igual del mismo tipo sería un error de datos. El `periodo` permite filtrar por cuatrimestre sin obligar a incluirlo en la PK compuesta.

---

### D4 — Generación de fragmento LMS como operación de solo lectura

**Decisión**: `GET /api/fechas-academicas/fragmento-lms?materia_id=&cohorte_id=` devuelve un string markdown/texto plano con las fechas evaluativas en formato publicable. No crea ni modifica nada.

**Alternativa considerada**: endpoint POST que "publica" el fragmento directamente al LMS.

**Razón del rechazo**: la integración con Moodle Web Services es responsabilidad del módulo de integración (C-15). Este endpoint solo genera el texto — el coordinador lo copia manualmente, igual que en F6.4 para encuentros.

---

### D5 — Arquitectura estándar del proyecto

Ambos módulos siguen estrictamente `Routers → Services → Repositories → Models`:
- `app/models/programa_materia.py`, `app/models/fecha_academica.py`
- `app/schemas/programas.py`, `app/schemas/fechas_academicas.py`
- `app/repositories/programa_materia_repository.py`, `app/repositories/fecha_academica_repository.py`
- `app/services/programa_materia_service.py`, `app/services/fecha_academica_service.py`
- `app/routers/programas.py`, `app/routers/fechas_academicas.py`

Toda query filtra por `tenant_id` en el repositorio. Los servicios nunca acceden directamente a la DB.

## Risks / Trade-offs

- **[Riesgo] Colisión con módulo de Evaluación (E14)**: `FechaAcademica` y `Evaluacion` tienen campos parecidos (tipo, cohorte, materia). Son entidades distintas — `Evaluacion` gestiona convocatorias de coloquio con reservas y resultados; `FechaAcademica` solo calendariza la fecha. Si en el futuro se decide unificarlas, habrá migración de datos. → **Mitigación**: documentar claramente la separación en comentarios del modelo y en la spec.

- **[Riesgo] Referencia de archivo sin validación**: una `referencia_archivo` apuntando a un objeto inexistente no falla al crear el registro, solo falla al intentar acceder al archivo. → **Mitigación**: el endpoint puede aceptar una URL como texto opaco; el cliente que provee la referencia es responsable de su validez. Aceptable para governance BAJO.

- **[Trade-off] Upsert lógico en programas**: hacer soft delete del programa anterior al subir uno nuevo puede perder historial implícitamente. → **Aceptado**: el historial de versiones de programas no es un requerimiento en la KB actual. Si se necesita en el futuro, se agrega `version` al modelo.

## Migration Plan

1. Generar migración Alembic: `alembic revision --autogenerate -m "programa_materia_fecha_academica"`.
2. Revisar el script generado y ajustar índices UNIQUE condicionales (para soft delete).
3. `alembic upgrade head` en el entorno de desarrollo.
4. Ejecutar tests antes de merge.
5. **Rollback**: `alembic downgrade -1` elimina ambas tablas (DROP TABLE). No hay datos previos en producción para este módulo.

## Open Questions

- **OQ-1**: ¿El fragmento LMS para fechas académicas debe usar el mismo formato que el generado para encuentros (F6.4), o tiene su propia plantilla? → Asumido: plantilla simple markdown con tabla. Si coordinación define un formato diferente, se actualiza el servicio de generación sin cambiar el contrato del endpoint.
- **OQ-2**: ¿`ProgramaMateria` necesita un campo `vigente_desde`/`vigente_hasta` para soportar programas históricos en un futuro? → Asumido que NO para este change; `cargado_at` es suficiente para auditoría.
