# Registro de Decisiones y Cambios — activia-trace

> Historial de decisiones técnicas, cambios de configuración, gotchas y aprobaciones tomadas durante las sesiones de implementación.
> Formato: fecha · change afectado · decisión · motivo.

---

## Sesión 2026-06-05

### Setup del proyecto (pre-implementación)

#### Skills instaladas
| Skill | Installs | Motivo |
|-------|----------|--------|
| `fastapi-python` (mindrally) | 9.7K | Patrones FastAPI/Pydantic para todo el backend |
| `sqlalchemy-postgres` (cfircoo) | 269 | SQLAlchemy async, TypeDecorator, Alembic |
| `devops-engineer` (jeffallan) | 5.8K | Dockerfile multi-stage, docker-compose, Easypanel |
| `tailwind-design-system` (davila7) | 16 | Design tokens, CVA, sistema de componentes (C-21+) |
| `python-testing` (laurigates) | 131 | pytest async, TDD, fixtures — reemplaza pytest de bobmatnyc (repo cambió) |
| `two-factor-authentication-best-practices` (better-auth) | 17.2K | TOTP enroll/verify, gate pre-auth, recovery codes (C-03) |

**Skills globales ya disponibles** (no instaladas en sesión): `frontend-design`, `vercel-react-best-practices`, `web-design-guidelines`, `dashboard-crud-page`, `judgment-day`, `simplify`, `code-review`, `security-review`, `branch-pr`, `issue-creation`.

#### CLAUDE.md / AGENTS.md — actualizaciones
1. **Skills Disponibles** — tabla reemplazada con nombres reales instalados + sección "Skills Reference" completa (trigger conditions "disparar cuando / NO cuando" para cada skill + combinaciones frecuentes por tipo de change).
2. **Roadmap de Changes** — expandido: anatomía de un change, ciclo de vida `[ ]→[x]`, 4 reglas de gates, instrucción exacta para marcar `[x]`, tabla de preguntas abiertas bloqueantes (PA-01/PA-07→C-06, PA-22/PA-23/PA-25→C-18).
3. **Flujo de Trabajo** — expandido de 6 a 7 pasos con detalle operacional en pasos 2, 3 y 7.
4. **Eliminado** el "Gap conocido" incorrecto sobre `vercel-react-best-practices` (sí estaba instalada globalmente).
5. **Agregado** `two-factor-authentication-best-practices` en Skills Reference (C-03).

---

### C-01 `foundation-setup` — 2026-06-05 ✅

#### Decisiones de implementación
| Decisión | Motivo |
|----------|--------|
| `uv` no disponible → usar `pip` | `uv` no estaba instalado en el entorno; documentado en pyproject.toml |
| `setuptools.build_meta` sobre `setuptools.backends.legacy:build` | `backends.legacy` no disponible en pip 24 del entorno |
| Fixture httpx usa `app.router.lifespan_context(app)` | `ASGITransport` no dispara lifespan automáticamente |
| `asyncio.WindowsSelectorEventLoopPolicy()` en `alembic/env.py` y `workers/main.py` | asyncpg + Windows + Python 3.13 requiere SelectorEventLoop en todo `asyncio.run()` standalone |

#### Bug corregido
- **Test `test_health_returns_200_even_if_db_down`**: `monkeypatch.setattr(deps, "get_db", ...)` no alcanza FastAPI porque `Depends(get_db)` captura la referencia original. Solución: usar `app.dependency_overrides[get_db] = broken_stub`.
- **Segunda capa del bug**: el stub no puede lanzar excepción antes del `yield` (se propaga antes de llegar al router). Solución: el stub hace `yield AsyncMock()` con `mock.execute.side_effect = SQLAlchemyError(...)`.

#### Variables de entorno para tests (en conftest.py como defaults)
```
DATABASE_URL=postgresql+asyncpg://activia:changeme@localhost:5432/activia_trace
DATABASE_URL_TEST=postgresql+asyncpg://activia:changeme@localhost:5432/activia_trace
SECRET_KEY=supersecretkeyforjwttokensatleast32charslong!
ENCRYPTION_KEY=encryptionkey32byteslong12345678
```

#### Resultado
- **22/22 tests** verdes con PostgreSQL en Docker (`docker-compose up -d postgres`)
- Archivado: `openspec/changes/archive/2026-06-05-foundation-setup/`

---

### C-02 `core-models-y-tenancy` — 2026-06-05 ✅

#### Decisiones de implementación
| Decisión | Motivo |
|----------|--------|
| UUID client-side: `event.listens_for(cls, 'init')` en `__init_subclass__` | `mapped_column(default=uuid4)` dispara en INSERT, no en `__init__`. Se necesita el ID antes del flush para relaciones en memoria. |
| `values_callable=lambda obj: [e.value for e in obj]` en `Enum(TenantEstado)` | Por defecto SQLAlchemy almacena el `.name` del enum (minúsculas); se necesita almacenar 'Activo'/'Inactivo' como valores de string. |
| `sa.Enum(name='tenant_estado').drop(op.get_bind(), checkfirst=True)` en downgrade | Alembic no borra el tipo Enum de PostgreSQL automáticamente en el downgrade; hay que hacerlo manualmente. |
| Solo `index=True` en `mapped_column`, no `Index()` adicional | Combinar ambos para la misma columna crea dos índices con el mismo nombre (error). |
| Tabla efímera para test `EncryptedString` TypeDecorator | `EncryptedString` no tiene tabla propia en C-02 (Tenant no tiene PII). Test crea modelo + tabla de test in-memory via `Base.metadata.create_all` / `drop_all`. |

#### Resultado
- **73/73 tests** verdes, 90% coverage
- Archivado: `openspec/changes/archive/2026-06-05-core-models-y-tenancy/`

---

### C-03 `auth-jwt-2fa` — 2026-06-05 (en progreso)

#### Explore pre-propose — decisiones pre-aprobadas

**D-REFRESH — Refresh tokens con family invalidation**
- Tabla `refresh_tokens`: `jti` (PK), `user_id`, `tenant_id`, `parent_jti` (nullable), `family_root_jti`, `expires_at`, `revoked_at` (null=activo), `created_at`.
- Family invalidation: replay de un jti ya rotado → revocar toda la familia (`WHERE family_root_jti = ?`). Señal de robo de token.
- Identidad siempre del JWT verificado, nunca del body del request.

**D-2FA — JWT temporal stateless para gate MFA**
- Login con 2FA activo → `{"mfa_token": jwt(mfa_pending=true, user_id, exp=5min), "mfa_required": true}`. No se emite access+refresh todavía.
- `POST /api/auth/2fa/verify` valida el `mfa_token` + código TOTP → emite access+refresh real.
- Stateless: sin tabla adicional para el challenge de MFA.

**D-RATE-LIMIT — Custom dict en memoria, solo cuenta 401s**
- `core/rate_limit.py`: `{(ip, email): [timestamps]}` limpiando entradas > 60s.
- Solo se registra un intento fallido (401) — logins exitosos no cuentan.
- Reseteable en tests; no depende de SlowAPI (que tiene MemoryStorage persistente entre tests).

**D-USUARIO — Tabla `usuarios` mínima para auth**
- C-03 crea `usuarios` con campos de auth: `id`, `tenant_id`, `email` (EncryptedString), `password_hash` (Argon2id), `totp_secret` (nullable, EncryptedString), timestamps, soft delete.
- Sin PII completa (legajo, nombre, DNI, CUIL, CBU) — esos son C-07.
- C-07 expande la misma tabla `usuarios` con una migración adicional.
- Todas las tablas nuevas llevan `tenant_id` (regla dura).

#### Aprobaciones explícitas
| # | Decisión aprobada | Fecha |
|---|------------------|-------|
| 1 | `email_lookup_hash` en tabla `usuarios` | 2026-06-05 |

**Detalle OQ-AUTH-1 → `email_lookup_hash` aprobado**:
`EncryptedString` usa nonce aleatorio → no se puede hacer `WHERE email = ?` para el login lookup. Solución aprobada: columna `email_lookup_hash` (HMAC-SHA256 determinista, indexada, única por tenant). Se usa solo para lookup; el email en claro vive solo en `email` (EncryptedString).

#### Preguntas abiertas conocidas (no bloquean apply)
- **OQ-AUTH-2**: claim `roles` en JWT va como `[]` placeholder hasta que C-04 pueble la matriz RBAC.
- **OQ-AUTH-3**: `forgot` endpoint genera y persiste el token pero NO envía email — eso es el worker de comunicaciones (changes posteriores).
- Deuda: rate limiter en memoria no escala horizontalmente (OK para MVP single-instance).

#### Bug crítico corregido durante apply
**Family invalidation en el error path**: `revoke_family()` debe commitear aunque se esté levantando un `HTTPException 401`. El endpoint `/refresh` envuelve la llamada al servicio en try/except que commitea las escrituras pendientes antes de re-lanzar la excepción — de lo contrario la revocación de familia no persiste en el camino de error.

#### Resultado
- **160/160 tests** verdes, 92% coverage
- Archivado: `openspec/changes/archive/2026-06-06-auth-jwt-2fa/`
- CHANGES.md → C-03 `[x]` completo

---

## Infraestructura local

| Componente | Config |
|------------|--------|
| PostgreSQL | Docker (`docker-compose up -d postgres`), user: `activia`, password: `changeme`, db: `activia_trace`, port: 5432 |
| pgAdmin | Error `No module named 'pgadmin'` — conflicto Python path. No es necesario para el proyecto; usar psql o DBeaver. |
| Docker Desktop | Debe estar corriendo antes de `docker-compose up`. Contexto: `default` (no `desktop-linux`). |
| Python | 3.13.2 en `C:\Python313` |
