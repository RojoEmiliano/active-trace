# Proposal: cors-production-hardening

**Change**: `cors-production-hardening`
**Type**: fix
**Governance**: MEDIO (modifica configuración de seguridad cross-cutting — afecta todos los endpoints)
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

`backend/app/main.py` línea 185 tiene `allow_origins=["*"]` hardcodeado con un TODO que lleva desde el commit inicial:

```python
# CORS — permissive in development, tighten in production via env config.
application.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: restrict in production via settings
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

`backend/app/core/config.py` no tiene ningún campo `allowed_origins`. El TODO existe pero no tiene camino de implementación.

Para un sistema que maneja CBU, DNI y CUIL cifrados con AES-256 y opera con JWT de corta duración, tener CORS completamente abierto en producción significa que cualquier origen puede hacer requests con las credenciales del usuario autenticado. Esto niega parcialmente la protección que dan la cookie/header de autenticación — un atacante puede construir una página maliciosa que ejecute requests autenticados en nombre de un usuario que visite esa página.

El fix es mecánico: agregar `allowed_origins: list[str]` a `Settings`, leer su valor en `_register_middleware()`, y documentar el formato en `.env.example`. El valor por defecto para desarrollo sigue siendo amplio (`["http://localhost:5173", "http://localhost:3000"]`), pero en producción el operador puede restringirlo a los dominios reales de la aplicación.

**Success looks like**:
- `backend/app/main.py` no contiene `"*"` hardcodeado en `allow_origins`.
- `backend/app/core/config.py` tiene `allowed_origins` con validador que acepta `"*"` como wildcard especial (para facilitar el desarrollo).
- `backend/.env.example` documenta la variable con un comentario explicando el formato.
- `pytest backend/tests/` verde sin regresar tests de configuración o middleware.
- Correr con `ALLOWED_ORIGINS=https://app.miinstitucion.edu.ar,https://admin.miinstitucion.edu.ar` restringe correctamente CORS.

---

## 2. Scope

### Commit 1 — `fix(config): cors allowed_origins desde env`

**`backend/app/core/config.py`**:
- Agregar campo `allowed_origins: list[str] = Field(default=["http://localhost:5173", "http://localhost:3000"])`.
- Agregar `@field_validator("allowed_origins")` que acepta una string separada por comas como entrada (para facilitar el seteo desde `.env`: `ALLOWED_ORIGINS=url1,url2`) y la parsea a lista, O acepta directamente una lista JSON.
- Documentar en el docstring de la clase el formato de `ALLOWED_ORIGINS`.

**`backend/.env.example`**:
- Agregar `ALLOWED_ORIGINS=http://localhost:5173` con comentario: `# Orígenes CORS permitidos, separados por coma. En producción: https://tu-dominio.com`.

**`backend/app/main.py`** (línea 183–189):
- En `_register_middleware()`: obtener `settings = get_settings()` y usar `settings.allowed_origins` en lugar de `["*"]`.
- Eliminar el `# TODO` comment.

---

## 3. Out of Scope

- No se decide qué orígenes van en producción — esa es una decisión de operaciones/deploy, no de este change.
- No se endurecen `allow_methods` ni `allow_headers` — quedan en `["*"]` para no romper flujos existentes.
- No se agrega tests de integración de CORS (el middleware es de FastAPI/Starlette, ya testeado upstream).
- No se modifica ningún otro middleware ni configuración de seguridad.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| El cambio en `Settings` puede fallar si `extra='forbid'` rechaza `ALLOWED_ORIGINS` por el formato de parsing (string vs lista). | El `field_validator` debe manejar ambos casos: string con comas → split, lista JSON → usar directamente. Testear con `ALLOWED_ORIGINS=http://localhost:5173` y con `ALLOWED_ORIGINS=["http://localhost:5173"]`. |
| Si no se setea `ALLOWED_ORIGINS` en producción, el default de desarrollo queda activo. | El default es restrictivo (localhost only) en producción real — no incluye `"*"`. Documentar claramente en `.env.example` que el operador debe sobreescribir para producción. |
| `get_settings()` se llama dos veces en `_register_middleware()` si ya se llama en `create_app()`. | Pasar `settings` como parámetro a `_register_middleware(application, settings)` en lugar de llamar `get_settings()` de nuevo. |
