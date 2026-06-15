# Design: cors-production-hardening

**Phase**: design | **Governance**: MEDIO | **Status**: designed

---

## Architecture approach

Cambio en tres archivos, sin lógica de negocio nueva. El patrón es el mismo que ya se usa para `secret_key` y `encryption_key` en `config.py`: campo en `Settings` con validador, consumido en el bootstrap de la app.

El único punto no obvio es el parsing de `ALLOWED_ORIGINS` desde `.env`: Pydantic-settings no parsea listas separadas por comas automáticamente para `list[str]`. Se usa un `field_validator` que detecta si el valor es una string y la divide por comas.

**Decisión de diseño — default en desarrollo vs producción**:
El default `["http://localhost:5173", "http://localhost:3000"]` es intencional:
- Cubre el puerto de Vite (5173) y un puerto alternativo de dev (3000).
- No incluye `"*"` en el default → si alguien despliega sin configurar CORS, el origen de producción queda bloqueado (error visible), no abierto. Fail-secure.
- Para desarrollo local con un origen diferente, el dev agrega `ALLOWED_ORIGINS=http://localhost:XXXX` en su `.env`.

**Decisión sobre `_register_middleware` y `get_settings()`**:
Actualmente `_register_middleware(application)` no recibe settings. Para evitar una segunda llamada a `get_settings()`, refactorizar la firma a `_register_middleware(application, settings)` y pasar el objeto ya construido desde `create_app()`.

---

## Component / data-flow map

No hay cambio en flujo de datos en runtime. El único cambio observable: en producción con `ALLOWED_ORIGINS` configurado correctamente, el header `Access-Control-Allow-Origin` solo aparece para los orígenes listados.

```
.env / entorno
  ALLOWED_ORIGINS=https://app.miinstitucion.edu.ar,https://admin.miinstitucion.edu.ar
       │
       ▼
Settings.allowed_origins: list[str] = ["https://app.miinstitucion.edu.ar", "https://admin.miinstitucion.edu.ar"]
       │
       ▼
_register_middleware(app, settings)
  └── CORSMiddleware(allow_origins=settings.allowed_origins)
```

---

## Implementation details

### 1. `backend/app/core/config.py`

Agregar el campo y el validador (después del campo `worker_interval_seconds`, antes de los campos de OpenTelemetry):

```python
# --- CORS ---
allowed_origins: list[str] = Field(
    default=["http://localhost:5173", "http://localhost:3000"],
    description=(
        "Orígenes CORS permitidos. En .env, separar por coma: "
        "ALLOWED_ORIGINS=https://app.dominio.com,https://admin.dominio.com"
    ),
)

@field_validator("allowed_origins", mode="before")
@classmethod
def parse_allowed_origins(cls, v: object) -> list[str]:
    """Accept comma-separated string or list from env."""
    if isinstance(v, str):
        return [origin.strip() for origin in v.split(",") if origin.strip()]
    return v  # already a list (JSON-parsed by pydantic-settings)
```

**Nota sobre `extra='forbid'`**: la clase Settings ya tiene `extra='forbid'` en `model_config`. El campo `allowed_origins` es un campo declarado, no extra — no hay conflicto.

**Nota sobre pydantic-settings y listas**: con `pydantic-settings`, si `ALLOWED_ORIGINS` en el env es un JSON array (`["url1","url2"]`), pydantic-settings lo parsea directamente. Si es una string con comas (el formato más amigable para `.env`), el `field_validator` con `mode="before"` lo intercepta y parsea. El validador con `mode="before"` recibe el valor crudo antes de que pydantic intente coercionar a `list[str]`.

También actualizar el docstring de la clase `Settings`:
```python
"""
...
Optional variables (have defaults):
...
- ALLOWED_ORIGINS: CORS allowed origins, comma-separated. Default: localhost dev ports.
"""
```

### 2. `backend/.env.example`

Agregar después de la sección `# Comunicaciones` o en una nueva sección `# CORS`:

```dotenv
# --- CORS ---
# Orígenes permitidos, separados por coma.
# En desarrollo: el default (localhost:5173, localhost:3000) es suficiente.
# En producción: especificar los dominios reales.
# ALLOWED_ORIGINS=https://app.miinstitucion.edu.ar,https://admin.miinstitucion.edu.ar
ALLOWED_ORIGINS=http://localhost:5173
```

### 3. `backend/app/main.py`

**Cambio 1** — firma de `_register_middleware` (línea 170):
```python
# ANTES
def _register_middleware(application: FastAPI) -> None:

# DESPUÉS
def _register_middleware(application: FastAPI, settings: Settings) -> None:
```

Importar `Settings` desde `app.core.config` si no está importado (ya importa `get_settings`).

**Cambio 2** — llamada en `create_app` (línea 98):
```python
# ANTES
_register_middleware(application)

# DESPUÉS
_register_middleware(application, settings)
```

**Cambio 3** — el middleware CORS (líneas 183–189):
```python
# ANTES
application.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: restrict in production via settings
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# DESPUÉS
application.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## Verification

```bash
# 1. Verificar que el TODO desaparece
grep -n 'TODO.*restrict.*production\|allow_origins=\["\\*"\]' backend/app/main.py
# → 0 matches

# 2. Cargar settings con ALLOWED_ORIGINS desde env
cd backend && python -c "
import os
os.environ['ALLOWED_ORIGINS'] = 'https://app.test.com,https://admin.test.com'
from app.core.config import get_settings
s = get_settings()
print(s.allowed_origins)
# Expected: ['https://app.test.com', 'https://admin.test.com']
"

# 3. Verificar que el default carga sin ALLOWED_ORIGINS en env
cd backend && python -c "
from app.core.config import get_settings
s = get_settings()
print(s.allowed_origins)
# Expected: ['http://localhost:5173', 'http://localhost:3000']
"

# 4. Test de arranque completo
cd backend && python -c "from app.main import create_app; app = create_app(); print('OK')"

# 5. Suite de tests
pytest backend/tests/ -v --tb=short
```
