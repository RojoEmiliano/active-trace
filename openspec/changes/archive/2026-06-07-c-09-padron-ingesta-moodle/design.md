## Context

El sistema necesita gestionar el padrón de alumnos de forma versionada: cada carga reemplaza la activa sin destruir el historial. La fuente puede ser un archivo xlsx/csv (fallback manual para tenants sin Moodle configurado) o Moodle Web Services (sync automática). La ingesta es el punto de entrada de todos los flujos posteriores (calificaciones, detección de atrasos, comunicaciones).

Estado actual: modelos Materia, Cohorte, Usuario y Asignacion ya implementados (C-06, C-07). No existe todavía la entidad padrón.

## Goals / Non-Goals

**Goals**
- Modelos `VersionPadron` + `EntradaPadron` con constraint única `(tenant_id, materia_id, cohorte_id, activa=True)`.
- Import desde xlsx/csv: parse columnas, normalizar email, upsert por email dentro de la versión.
- Cliente `moodle_ws.py` async para `get_enrolled_users` y `get_course_grades`.
- Sync on-demand vía endpoint; sync nocturna queda fuera de este change (worker C-12).
- Vaciado de materia (F1.5): soft-delete de EntradaPadron + VersionPadron de la tripleta; no borrar otras.

**Non-Goals**
- Importar calificaciones (C-10).
- Sync nocturna automática (C-12).
- Parsing de actividades LMS (C-10).

## Decisions

### D1 — Versionado: flag `activa` en VersionPadron

**Decisión**: columna booleana `activa` + `UniqueConstraint("tenant_id", "materia_id", "cohorte_id", where="activa = TRUE")` (partial index PostgreSQL). Activar una nueva versión hace UPDATE SET activa=False en la anterior dentro de la misma transacción.

**Alternativa descartada**: columna `version_activa_id` en Materia/Cohorte → crea FK circular y complica el modelo; el flag es más simple y legible.

### D2 — Email de EntradaPadron cifrado (AES-256)

**Decisión**: `EntradaPadron.email` se almacena cifrado igual que `Usuario.email` usando `EncryptedString`. El lookup/match con usuarios del sistema se realiza comparando el hash (igual que `email_lookup_hash` en Usuario).

**Razón**: PII sensible; la regla dura #12 exige AES-256 para datos como email en reposo.

### D3 — Moodle WS: cliente httpx async, timeout configurable, retry 1 vez

**Decisión**: `MoodleWSClient(base_url, token, timeout)` usando `httpx.AsyncClient`. Errores de red o HTTP ≠ 2xx → `HTTPException(502)`. Retry = 1 intento adicional antes de propagar el 502.

**Alternativa descartada**: requests síncrono + threadpool → bloquea el event loop bajo carga; httpx async es la elección correcta para FastAPI.

### D4 — Import xlsx/csv: openpyxl + csv stdlib, detección de hoja activa

**Decisión**: xlsx → openpyxl primera hoja activa; csv → `csv.DictReader` con encoding utf-8-sig (BOM). Columnas esperadas (case-insensitive): `nombre`, `apellidos`, `email`, `comision` (opcional). Filas con email vacío se omiten con warning en el detalle de retorno.

**Razón**: flexibilidad máxima sin overhead de pandas; openpyxl es ligero y está bien soportado.

### D5 — Preview antes de confirmar: dos pasos en el endpoint

**Decisión**: `POST /api/v1/padron/cargar?confirmar=false` (default) retorna preview (filas parseadas, warnings, conteo) sin persistir. `POST /api/v1/padron/cargar?confirmar=true` persiste. El cliente hace dos requests.

**Alternativa**: endpoint separado `/preview` → duplica la lógica de parsing; query param es más simple.

## Risks / Trade-offs

- **[Riesgo] Moodle no responde** → mitiga: timeout corto (10s), retry 1 vez, 502 explicativo con mensaje
- **[Riesgo] Archivo xlsx con miles de filas** → mitiga: límite de 5000 filas en validación inicial; streaming chunk por chunk en el parse
- **[Riesgo] Email cifrado hace imposible lookup directo en DB** → mitiga: guardar también `email_lookup_hash` (HMAC-SHA256) en EntradaPadron igual que en Usuario

## Migration Plan

1. Alembic `0005_version_padron_entrada_padron.py`: crear `version_padron` y `entrada_padron`.
2. No hay datos previos que migrar (tablas nuevas).
3. Rollback: `alembic downgrade -1` elimina ambas tablas (no existen aún en prod).

## Open Questions

- ¿El campo `comision` en EntradaPadron es texto libre o debe validarse contra `Asignacion.comisiones`? → Asumimos texto libre por ahora; la validación cruzada es parte de C-10.
- ¿La sync on-demand con Moodle requiere configuración por tenant (token Moodle)? → Sí; el token Moodle se guarda cifrado en la tabla `TenantConfig` (fuera de scope de este change); el cliente recibirá el token desde settings si no existe config de tenant.
