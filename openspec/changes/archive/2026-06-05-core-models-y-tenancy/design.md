## Context

C-01 (foundation-setup, archivado) dejó el backend ejecutable con Clean Architecture, SQLAlchemy 2.0 async sobre PostgreSQL, `Base` declarativa en `core/database.py`, `get_db` (sesión por request) y los slots transversales de `core/` reservados con docstrings de intención. Específicamente para este change:

- `core/config.py` ya expone `Settings.encryption_key` (validado a exactamente 32 chars) y `Settings.database_url` / `database_url_test`.
- `core/database.py` ya expone `Base`, `init_engine`, `get_session_factory`, `get_db`.
- `core/tenancy.py` está reservado con docstring que enumera exactamente las responsabilidades de C-02 (modelo Tenant, resolver, `TenantMixin`, repository genérico tenant-scoped).
- `core/security.py` está reservado para C-03 — pero el helper de **cifrado PII AES-256** es responsabilidad de C-02 (es prerequisito de cualquier modelo con `[cifrado]`). Este change implementa **solo** la utilidad de cifrado en `core/security.py`; JWT/Argon2id/2FA quedan intactos para C-03.
- `alembic/` está inicializado (env.py async) sin migraciones de dominio.

El contrato de arquitectura está cerrado: **ADR-002 multi-tenancy row-level** (una sola DB, columna `tenant_id` en toda tabla, repositories filtran por tenant por defecto) y **AES-256 para PII en reposo** (`docs/ARQUITECTURA.md §6, §5.4, §10`). El modelo de datos (`knowledge-base/04`) define `Tenant` como raíz: toda entidad lleva `tenant_id`; los atributos `[cifrado]` son email PII, DNI, CUIL, CBU, alias_cbu.

Governance del dominio: **CRÍTICO**. Las decisiones de scope de tenant, soft delete y cifrado son invariantes de seguridad; un error es fuga de datos cruzada entre tenants o exposición de PII. Por eso este diseño se aprueba antes de escribir código en apply.

## Goals / Non-Goals

**Goals:**

- Definir el modelo `Tenant` (tabla `tenants`) como raíz del aislamiento, con UUID v4, `slug` único, `estado`, timestamps y soft delete.
- Definir el mixin base que toda entidad de dominio hereda: `id` (UUID v4), `tenant_id` (FK → `tenants`, NOT NULL), `created_at`, `updated_at`, `deleted_at`.
- Definir un `BaseRepository` genérico cuyo scope de tenant esté **ON por defecto** (no opt-in): cada query filtra por `tenant_id` y por `deleted_at IS NULL`. El bypass es explícito y excepcional.
- Definir la utilidad de cifrado AES-256 en reposo (`encrypt_pii` / `decrypt_pii`) con round-trip determinista en lectura, usando `ENCRYPTION_KEY`.
- Una sola migración Alembic (`001`) con **solo** la tabla `tenants`.
- Garantizar por tests (DB real) las cuatro invariantes: aislamiento, soft delete, round-trip de cifrado, timestamps.

**Non-Goals:**

- Modelar entidades de dominio concretas (Usuario, Carrera, Materia, etc.) — eso es C-03 / C-06+. Este change solo crea la base que esas entidades heredan.
- JWT, Argon2id, refresh rotation, 2FA — son C-03 (aunque viven en el mismo `core/security.py`, no se tocan aquí).
- Resolución del tenant desde el JWT (`get_tenant` en `dependencies.py`) — depende de C-03 (no hay JWT todavía). C-02 entrega el **resolver de tenant a partir de un `tenant_id` ya provisto** (mecánica de scoping), no la extracción del claim.
- RBAC / `require_permission` — C-04.
- Migraciones de entidades de dominio — cada una con su propia migración en su change.

## Decisions

### D1 — `Tenant` es la única tabla sin `tenant_id`

`tenants` es la raíz del aislamiento: no se auto-referencia con `tenant_id`. Hereda `TimestampMixin` + `SoftDeleteMixin` pero **no** `TenantMixin`. Atributos:

```
tenants {
  id          : UUID PK (uuid4, default server/client-side)
  slug        : str  UNIQUE NOT NULL   — identificador URL-safe estable de la institución
  nombre      : str  NOT NULL
  estado      : enum (Activo | Inactivo)  default Activo
  created_at  : timestamptz NOT NULL
  updated_at  : timestamptz NOT NULL
  deleted_at  : timestamptz NULL
}
```

- **`slug` único** (no `id`) es el selector externo legible; el `id` UUID es el selector interno. El KB no define explícitamente atributos de Tenant (E1 es Carrera), así que se adopta el mínimo viable consistente con §6 (config por tenant llega como columnas/tabla aparte en changes futuros). `slug` se elige sobre "subdominio" porque el resolver real (extraer tenant del JWT/host) es C-03.
- **Alternativa descartada**: `Tenant` con `tenant_id` autorreferencial. Descartada: introduce un ciclo conceptual y no aporta aislamiento (un tenant no se aísla de sí mismo).

### D2 — Tres mixins componibles, no un mixin monolítico

Se separan tres responsabilidades en mixins independientes para componer con precisión:

- `UUIDPrimaryKeyMixin` → `id: Mapped[UUID]` con `default=uuid4`, PK.
- `TimestampMixin` → `created_at` (default now), `updated_at` (default now, `onupdate=now`).
- `SoftDeleteMixin` → `deleted_at: Mapped[datetime | None]` (nullable) + helper de marcado.
- `TenantMixin` → `tenant_id: Mapped[UUID]` FK → `tenants.id`, NOT NULL, indexado.

**Composición de dominio**: una entidad de dominio hereda `(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin)`. `Tenant` hereda todos **menos** `TenantMixin` (D1).

- **`tenant_id` indexado**: todo query de dominio filtra por él → índice obligatorio para no degradar (row-level con una sola DB). Se evalúa índice compuesto `(tenant_id, deleted_at)` en cada modelo concreto, no en el mixin.
- **Alternativa descartada**: un único `DomainBase` con todo. Descartada: `Tenant` necesita timestamps + soft delete pero no `tenant_id`; mixins componibles evitan la excepción incómoda y dejan reusar piezas (p. ej. una futura tabla global de tenant que no quiera soft delete).
- **UUID v4 client-side (`default=uuid4`)** sobre `gen_random_uuid()` server-side: permite conocer el `id` antes del flush (útil para relaciones en memoria y tests deterministas), sin acoplar a una extensión de PG. Columna física `UUID` nativa de PostgreSQL.

### D3 — Repository genérico tenant-scoped: scope ON por defecto, bypass explícito

`BaseRepository[ModelT]` recibe en su construcción la `AsyncSession` y el `tenant_id` del contexto. **Todo método de lectura aplica `WHERE tenant_id = :tenant_id AND deleted_at IS NULL` automáticamente.** El llamador no puede "olvidarse" del scope porque no existe el camino sin él en la API normal.

- API base: `get_by_id`, `list`, `add`, `soft_delete`, `exists`. Todas tenant-scoped.
- **Escritura**: `add` setea `tenant_id` desde el contexto del repo (no confía en el `tenant_id` que traiga el objeto). Si el objeto trae un `tenant_id` distinto al del contexto → error (defensa contra cross-tenant write).
- **Bypass**: cualquier query sin scope de tenant (p. ej. operaciones de plataforma) requiere un método explícitamente nombrado y auditado (p. ej. `_unscoped_query`) — no es la ruta por defecto y queda fuera del scope de C-02 salvo lo mínimo para que `Tenant` mismo se gestione (el repo de `Tenant` no es tenant-scoped: opera sobre la tabla raíz).
- **Soft delete por defecto**: las lecturas excluyen `deleted_at IS NOT NULL`. Para incluir borrados (auditoría) habría un flag explícito; no es la ruta por defecto.
- **Identidad del tenant desde el contexto, nunca desde el request** (regla dura #8): el `tenant_id` que recibe el repo proviene de una dependency que lo resuelve server-side; en C-02 se inyecta directamente (el origen JWT real llega en C-03). El repo jamás lee `tenant_id` de un parámetro de negocio del cliente.
- **Alternativa descartada**: scope opt-in (`repo.list(tenant_id=...)`). Descartada frontalmente por la regla dura #9: el scope debe ser el default imposible de saltar por olvido, no un argumento que el llamador pueda omitir.
- **Alternativa considerada (no adoptada en C-02)**: PostgreSQL Row-Level Security nativo (políticas `USING tenant_id = current_setting(...)`). Más robusto a nivel DB, pero acopla a `SET LOCAL` por sesión y complica el pooling async; ADR-002 eligió scoping en repository. Se documenta como evolución futura posible, no se implementa aquí.

### D4 — Cifrado AES-256 de PII en reposo

Helper en `core/security.py`: `encrypt_pii(plaintext: str) -> str` / `decrypt_pii(ciphertext: str) -> str`, usando `Settings.encryption_key` (32 bytes ya validados).

- **Algoritmo**: AES-256 en modo autenticado **GCM** (confidencialidad + integridad). Cada cifrado genera un **nonce aleatorio** de 96 bits; el formato almacenado es `base64(nonce || ciphertext || tag)`. Texto en columna `String`/`Text` (no `bytes`), portable.
- **No determinista por diseño**: el mismo plaintext produce distinto ciphertext (nonce aleatorio) → no se puede buscar por igualdad sobre la columna cifrada. Esto es correcto para PII (CBU, DNI). Si en un change futuro se necesita búsqueda por email cifrado, se resolverá con un hash ciego (HMAC) separado, no relajando GCM. Se anota como Open Question, no bloquea C-02.
- **Librería**: `cryptography` (pyca) — estándar, mantenida, primitivas AESGCM. Se agrega a `pyproject.toml`.
- **Nunca en logs ni respuestas**: el descifrado ocurre solo donde el caso de uso lo exige; los schemas Pydantic de respuesta no incluyen PII en claro salvo autorización explícita. El helper no loggea entradas ni salidas.
- **TypeDecorator opcional**: se puede ofrecer un `EncryptedString` (SQLAlchemy `TypeDecorator`) que cifre en `process_bind_param` y descifre en `process_result_value`, para declarar columnas `[cifrado]` declarativamente. Se incluye como utilidad para los modelos de C-03+, pero C-02 no tiene columnas PII propias (la tabla `tenants` no lleva PII), así que el `TypeDecorator` se entrega con su test de round-trip y queda listo para uso.
- **Alternativa descartada**: AES-CBC + HMAC manual. Descartada: GCM es AEAD en una sola primitiva, menos superficie de error que componer CBC+HMAC a mano.
- **Alternativa descartada**: cifrado determinista (SIV / nonce derivado del plaintext) por defecto. Descartada: filtra igualdad de valores (dos usuarios con el mismo DNI tendrían igual ciphertext); inseguro como default para PII.

### D5 — Migración 001: solo `tenants`

Una única migración en este change (regla dura), `alembic/versions/001_tenant.py`, que crea **exclusivamente** la tabla `tenants` con sus columnas (D1), el unique de `slug` y los índices base. El mixin y el repository **no generan tablas**; solo la entidad concreta `Tenant` lo hace. Las tablas de dominio que hereden el mixin tendrán cada una su propia migración en su propio change.

- `down_revision = None` si es la primera migración del proyecto (C-01 dejó Alembic sin migraciones de dominio).
- **Alternativa descartada**: incluir en 001 columnas/tabla de configuración por tenant. Descartada: fuera del scope de CHANGES.md para C-02; config por tenant llega en su módulo.

### D6 — TDD estricto del comportamiento

Todo lo testeable se escribe test-first (RED → GREEN → TRIANGULATE), con **DB real** (contenedor de test / `DATABASE_URL_TEST`), sin mocks de DB (regla dura #4). Cuatro suites obligatorias:

1. **Aislamiento multi-tenant**: sembrar datos de tenant A y tenant B; un repo con contexto de A nunca devuelve filas de B (lectura), y `add` con contexto de A no puede escribir como B. Triangular: id existente en B → `get_by_id` desde A devuelve `None`/404, no la fila de B.
2. **Soft delete**: `soft_delete` setea `deleted_at`; la fila desaparece de las lecturas por defecto pero sigue en la tabla físicamente (no hay DELETE). Triangular: re-listar no la trae; query directa a la tabla sí la encuentra con `deleted_at` no nulo.
3. **Cifrado AES-256 round-trip**: `decrypt_pii(encrypt_pii(x)) == x`; el ciphertext difiere del plaintext; dos cifrados del mismo plaintext difieren (nonce aleatorio); descifrar un ciphertext manipulado falla (integridad GCM).
4. **Mixin timestamps**: al crear, `created_at` y `updated_at` se setean; al actualizar, `updated_at` cambia y `created_at` no.

## Risks / Trade-offs

- **[Repository scope ON por defecto pero un dev usa la sesión cruda y saltea el repo]** → Mitigación: regla dura #11 (Services nunca acceden a DB directo, siempre vía Repository) + code review; el `BaseRepository` es el único camino sancionado a la DB de dominio. Se documenta que tocar la sesión directo es un defecto.
- **[Cifrado GCM no permite buscar por la columna cifrada]** → Trade-off aceptado para C-02 (no hay búsqueda por PII en este change). Si C-03 necesita login por email, se añade columna HMAC ciega; se deja como Open Question, no se compromete el default seguro.
- **[`ENCRYPTION_KEY` de 32 chars ASCII vs 32 bytes]** → Mitigación: AESGCM requiere clave de 32 bytes; el helper usa `key.encode("utf-8")` y valida longitud de bytes == 32 (los 32 chars ASCII = 32 bytes; documentar que la clave debe ser ASCII de 32 chars, ya validado en `config.py`). Test que falle si la clave no produce 32 bytes.
- **[Rotación de `ENCRYPTION_KEY`]** → Fuera de scope de C-02. Cambiar la clave invalida los descifrados existentes. Se anota como Open Question (estrategia de rotación / re-cifrado), no bloquea: en C-02 no hay PII persistida todavía.
- **[UUID client-side podría colisionar]** → Probabilidad despreciable con uuid4; PK garantiza unicidad a nivel DB (conflicto → error explícito, no corrupción silenciosa).
- **[Dominio CRÍTICO sin aprobación humana]** → Mitigación: este diseño se aprueba antes de apply; las tasks marcan los puntos de checkpoint.

## Migration Plan

- **Deploy**: `alembic upgrade head` aplica `001_tenant` → crea la tabla `tenants`. No hay datos preexistentes (primer modelo de dominio del proyecto).
- **Rollback**: `alembic downgrade base` elimina `tenants` (no hay datos productivos en esta etapa). Trivial por ser la primera migración de dominio.
- **Sin migración de datos**: no hay estado previo que transformar.
- **Orden de habilitación**: tras este change, los modelos de C-03+ heredan el mixin y usan el repository y el cifrado sin tocar el cimiento.

## Open Questions

- **Búsqueda por columna cifrada (email login)**: ¿se necesita en C-03? Si sí, columna HMAC-ciega adicional. No bloquea C-02 — se resuelve al diseñar el modelo Usuario.
- **Estrategia de rotación de `ENCRYPTION_KEY`**: re-cifrado por lotes vs. versionado de clave (prefijo de versión en el ciphertext). Se define cuando exista PII persistida (no en C-02). Recomendación a futuro: prefijo de versión en el formato `vN:base64(...)` para soportar rotación sin big-bang.
- **Atributos definitivos de `Tenant`**: el KB no define E-Tenant explícito; este change adopta el mínimo (`slug`, `nombre`, `estado`). La config por tenant (branding, plantillas, flags §6) se modela en su propio módulo. Confirmar que el mínimo es suficiente para C-03 (auth necesita resolver tenant por `slug`/host).
- **PA-01/PA-07/PA-22/PA-23/PA-25**: NO bloquean C-02 (son de C-06 y C-18). Anotado para trazabilidad.
