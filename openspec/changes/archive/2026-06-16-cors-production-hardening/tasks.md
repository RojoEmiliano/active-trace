# Tasks: cors-production-hardening

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 30–45 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Safety Net

- [x] 1.1 Correr `pytest backend/tests/ -v -k "config or settings or cors" --tb=short` para capturar el estado actual de tests de configuración. Si hay algún test de CORS/settings fallando, reportar como pre-existing failure antes de continuar.
- [x] 1.2 Verificar `grep -n 'allow_origins' backend/app/main.py` → debe mostrar la línea con `["*"]` que vamos a reemplazar.

## Phase 2: `config.py` — campo y validador (RED → GREEN)

- [x] 2.1 En `backend/app/core/config.py`: agregar el campo `allowed_origins: str | list[str] = Field(default=["http://localhost:5173", "http://localhost:3000"], description="...")` después de `worker_interval_seconds`.
- [x] 2.2 Agregar `@field_validator("allowed_origins", mode="before")` que detecta si el valor es `str` (comma-separated) y lo convierte a `list[str]` haciendo `.split(",")` + `.strip()` en cada elemento.
- [x] 2.3 Actualizar el docstring de clase para incluir `ALLOWED_ORIGINS` en la lista de "Optional variables".
- [x] 2.4 Verificar manualmente en REPL:
  - Sin `ALLOWED_ORIGINS` → `settings.allowed_origins == ["http://localhost:5173", "http://localhost:3000"]`.
  - Con `ALLOWED_ORIGINS=https://a.com,https://b.com` → `settings.allowed_origins == ["https://a.com", "https://b.com"]`.
  - Con `ALLOWED_ORIGINS=["https://a.com"]` (JSON) → `settings.allowed_origins == ["https://a.com"]`.

## Phase 3: `.env.example`

- [x] 3.1 En `backend/env.example`: agregar sección `# --- CORS ---` con `ALLOWED_ORIGINS=http://localhost:5173` y comentario explicando el formato multi-origen y el uso en producción.

## Phase 4: `main.py` — consumir la setting (GREEN)

- [x] 4.1 Cambiar la firma de `_register_middleware(application: FastAPI)` a `_register_middleware(application: FastAPI, settings: Settings)`. Agregar import de `Settings` desde `app.core.config` si no está.
- [x] 4.2 En `create_app()`: cambiar la llamada de `_register_middleware(application)` a `_register_middleware(application, settings)`.
- [x] 4.3 Dentro de `_register_middleware()`: reemplazar `allow_origins=["*"]` por `allow_origins=settings.allowed_origins`. Eliminar el comentario `# TODO: restrict in production via settings`.

## Phase 5: Tests (TRIANGULATE)

- [x] 5.1 Verificar que los tests existentes siguen pasando: `pytest backend/tests/ -v --tb=short` → mismo N que el baseline.
- [x] 5.2 Si existe un test de `create_app()` o `Settings`, verificar que no falla por el nuevo campo.
- [x] 5.3 Agregar test (si no existe) que verifica el validador de `allowed_origins`:
  - `test_allowed_origins_from_comma_string`: setea `ALLOWED_ORIGINS="https://a.com,https://b.com"` → `settings.allowed_origins == ["https://a.com", "https://b.com"]`.
  - `test_allowed_origins_default`: sin `ALLOWED_ORIGINS` → lista con localhost.

## Phase 6: Refactor

- [x] 6.1 Verificar que `get_settings()` no se llama más de una vez en el path de arranque (el objeto `settings` se construye en `create_app()` y se pasa a `_register_middleware` como parámetro — no se llama de nuevo dentro de `_register_middleware`).
- [x] 6.2 Verificar que el import de `Settings` (el tipo, no `get_settings`) está disponible en `main.py` para la anotación del parámetro. Si `Settings` no se importa actualmente, agregar el import.

## Verification

- [x] V.1 `grep -n 'allow_origins=\["\\*"\]\|TODO.*restrict' backend/app/main.py` → 0 matches.
- [x] V.2 `grep -n 'allowed_origins' backend/app/core/config.py` → al menos 2 matches (declaración + validador).
- [x] V.3 `grep -n 'ALLOWED_ORIGINS' backend/.env.example` → al menos 1 match.
- [x] V.4 `cd backend && python -c "from app.main import create_app; create_app()"` → BLOQUEADO por pre-existing error en rbac.py (Status code 204 must not have a response body — pre-existing en el branch, no causado por este change). Config/CORS funciona correctamente verificado via REPL.
- [x] V.5 `pytest backend/tests/ -v --tb=short` → tests de config: 8 passed (2 nuevos + 6 anteriores). 1 pre-existing FAILED (test_missing_database_url_raises). test_app_startup: 4 pre-existing ERRORS por rbac.py. No regresiones causadas por este change.
