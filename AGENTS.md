# activia-trace — Instrucciones para Agentes

> Este archivo (y su copia `CLAUDE.md`) es lo PRIMERO que todo agente lee al entrar al repo.
> Generado a partir de `knowledge-base/`, `docs/ARQUITECTURA.md` y `CHANGES.md`. No editar a mano sin re-sincronizar ambos archivos.

**activia-trace** es una plataforma de gestión académica y trazabilidad multi-tenant que opera como capa de orquestación sobre Moodle: consolida calificaciones, detecta atrasos, gestiona comunicación saliente con aprobación, equipos docentes, encuentros, coloquios, liquidaciones de honorarios y auditoría completa. Cada institución es un tenant aislado; el nombre del producto es *trace* — todo audita.

---

## Stack Tecnológico

Detalle completo en [docs/ARQUITECTURA.md §2](docs/ARQUITECTURA.md). Resumen funcional en [knowledge-base/02_descripcion_general.md](knowledge-base/02_descripcion_general.md).

### Backend
| Componente | Tecnología | Notas |
|------------|-----------|-------|
| Lenguaje | **Python 3.13** | snake_case en todo |
| Framework | **FastAPI** | API REST async |
| ORM | **SQLAlchemy 2.0** (async) | Queries SOLO en repositories |
| Migraciones | **Alembic** | Una migración por cambio de schema |
| Base de datos | **PostgreSQL** | JSONB para criterios/scores configurables |
| Validación | **Pydantic v2** | DTOs request/response; `extra='forbid'` |
| Auth | **JWT** (access corto + refresh rotation) + **Argon2id** | hashing de passwords |
| Cifrado en reposo | **AES-256** | PII sensible (CBU, DNI) y secretos |
| Background jobs | **Worker async** | cola de comunicaciones (Pend→Send→OK/Fail / Pend→Canc) |
| Integraciones | **N8N** + **Moodle Web Services** | cliente dedicado `moodle_ws.py` |
| Testing | **pytest** + coverage | ≥80% líneas, ≥90% reglas de negocio |

### Frontend
| Componente | Tecnología | Notas |
|------------|-----------|-------|
| Framework | **React 19** + **TypeScript** | Sin `any`, sin class components; ref como prop (sin `forwardRef`) |
| Bundler | **Vite** | HMR en dev |
| Server state | **TanStack Query** | Todo fetch pasa por hooks de `services/` |
| Forms | **React Hook Form + Zod** | Validación tipada |
| Estilos | **Tailwind CSS v4** | CSS-first config (`@theme`); sin `tailwind.config.ts`, sin CSS modules, sin inline (salvo valores dinámicos) |
| HTTP | **Axios** | Cliente centralizado en `@/shared/services/api` |
| Estructura | **Feature-based modules** | `features/{name}/{components,hooks,services,types,pages}` |

### Infraestructura
| Componente | Tecnología |
|------------|-----------|
| Contenedores | **Docker** + docker-compose (local y prod) |
| Deploy | **Easypanel** |
| Observabilidad | Logs estructurados JSON + **OpenTelemetry** |

---

## Base de Conocimiento

La fuente de verdad del dominio vive en `knowledge-base/` (agnóstica de tecnología). El detalle técnico vive en `docs/`. **Leé el archivo relevante ANTES de implementar.**

| Archivo | Cuándo leerlo |
|---------|---------------|
| [01_vision_y_objetivos.md](knowledge-base/01_vision_y_objetivos.md) | Entender propósito y alcance |
| [02_descripcion_general.md](knowledge-base/02_descripcion_general.md) | Sistema, integraciones, propiedades de seguridad |
| [03_actores_y_roles.md](knowledge-base/03_actores_y_roles.md) | Auth, RBAC, permisos, matriz de capacidades, impersonación |
| [04_modelo_de_datos.md](knowledge-base/04_modelo_de_datos.md) | Entidades, ERD, migraciones |
| [05_reglas_de_negocio.md](knowledge-base/05_reglas_de_negocio.md) | Reglas codificadas (RN-XX) |
| [06_funcionalidades.md](knowledge-base/06_funcionalidades.md) | Funcionalidades por épica |
| [07_flujos_principales.md](knowledge-base/07_flujos_principales.md) | Flujos E2E (importación, mensajería, auth) |
| [08_arquitectura_propuesta.md](knowledge-base/08_arquitectura_propuesta.md) | Patrones y estructura de producto |
| [09_decisiones_y_supuestos.md](knowledge-base/09_decisiones_y_supuestos.md) | Decisiones cerradas y supuestos base |
| [10_preguntas_abiertas.md](knowledge-base/10_preguntas_abiertas.md) | ⚠️ Inconsistencias a resolver ANTES de codear |
| [11_historias_de_usuario.md](knowledge-base/11_historias_de_usuario.md) | Historias (Connextra) + criterios de aceptación |
| [docs/PRD.md](docs/PRD.md) | Requerimientos de producto y RNF |
| [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) | Stack, Clean Architecture, estructura de directorios, seguridad |

> ⚠️ **Roles del dominio**: ALUMNO · TUTOR · PROFESOR · COORDINADOR · NEXO · ADMIN · FINANZAS. Leé `03_actores_y_roles.md` para internalizar el modelo de permisos ANTES de cualquier implementación.

> ⚠️ **Preguntas ALTA pendientes** (resolver antes de tocar el dominio afectado): **PA-01** catálogo de materias (Materia vs InstanciaDictado), **PA-07** cohortes ↔ carrera, **PA-22**/**PA-23** claves de Plus y acumulación en liquidaciones, **PA-25** semántica del rol NEXO. Ver [10_preguntas_abiertas.md](knowledge-base/10_preguntas_abiertas.md). No codees el módulo de liquidaciones (C-18) ni el de estructura académica (C-06) sin cerrar las preguntas que los bloquean.

---

## Skills Disponibles

<!-- Fuente de verdad: .atl/skill-registry.md (generado por skill-registry). Adaptar filas a las skills que lista el registry; fallback a .claude/skills/ y ~/.claude/skills/ si no existe. -->

| Agente | Rol | Skills que carga |
|--------|-----|------------------|
| **Backend Core** | FastAPI / SQLAlchemy / migraciones / modelos | `fastapi-python`, `sqlalchemy-postgres`, `python-testing` |
| **Backend Aux** | Servicios, integraciones, seguridad, performance | `fastapi-python`, `sqlalchemy-postgres`, `security-review` |
| **Frontend** | React / TanStack / Tailwind / E2E | `frontend-design`, `vercel-react-best-practices`, `tailwind-design-system`, `dashboard-crud-page`, `help-system-content` |
| **DevOps** | Contenedores / build / infra | `devops-engineer` |
| **Transversal** | Calidad / revisión adversarial | `judgment-day`, `simplify`, `code-review`, `security-review` |
| **Orquestación** | OPSX / docs / KB | `kb-creator`, `find-skills` |

> Los compact rules de cada skill los resuelve el orquestador desde `.atl/skill-registry.md` (generado por `skill-registry`; no versionado — no está en el repo). Esta tabla solo mapea skill→rol.

### Comandos OPSX disponibles

| Comando / Skill | Cuándo usarlo |
|-----------------|---------------|
| `/opsx:explore` | Antes de empezar un change complejo — pensar tradeoffs, clarificar requisitos. Sin implementación. |
| `/opsx:propose` | Para crear los artefactos de un change nuevo (proposal + design + specs + tasks). |
| `/opsx:apply` | Para implementar las tasks de un change ya propuesto. Delega a sub-agente con contexto completo. |
| `/opsx:archive` | Cuando el change está completo (tasks done, tests verdes). Cierra y sincroniza specs. |

### Combinaciones frecuentes por tipo de change

**Change de backend puro (C-05 a C-12, C-15 a C-17, C-19 a C-20):**
`/opsx:propose` → `fastapi-python` + `sqlalchemy-postgres` + `python-testing` → `simplify` → si CRÍTICO: `security-review` → `/opsx:archive`

**Change CRÍTICO (C-02, C-03, C-04, C-05, C-07, C-18):**
`/opsx:explore` → propuesta explícita → **aprobación humana explícita** → `/opsx:apply` con `fastapi-python` + `sqlalchemy-postgres` → `security-review` + `judgment-day` → `/opsx:archive`

**SPA shell + design system (C-21):**
`/opsx:propose` → `frontend-design` + `tailwind-design-system` + `vercel-react-best-practices` + `help-system-content` → `web-design-guidelines` → `/opsx:archive`

**Feature CRUD panel admin (C-22/23/24):**
`/opsx:propose` → `frontend-design` + `dashboard-crud-page` + `help-system-content` → `web-design-guidelines` → `judgment-day` si querés doble revisión → `/opsx:archive`

**Infraestructura / cimiento (C-01):**
`/opsx:apply` → `devops-engineer` + `fastapi-python` + `python-testing` → smoke tests verdes → `/opsx:archive`

---

## Roadmap de Changes

El plan de implementación completo está en [CHANGES.md](CHANGES.md). **Leer antes de cualquier `/opsx:propose`.**

### Anatomía de un change

Cada entrada en `CHANGES.md` tiene esta estructura — todos los campos son contratos, no sugerencias:

```
### [C-NN] `nombre-del-change`
- **Estado**: `[ ]` pendiente | `[x]` completo
- **Scope**: qué implementa exactamente (inmutable salvo decisión explícita del usuario)
- **Dependencias**: qué C-XX deben ser [x] antes de arrancar este change
- **Governance**: BAJO | MEDIO | ALTO | CRÍTICO
- **Leer antes**: archivos de KB obligatorios — sin leerlos no hay contrato de dominio
```

### Ciclo de vida de un change

```
[ ] pendiente  ──▶  en trabajo (OPSX apply activo)  ──▶  [x] completo
```

La transición a `[x]` ocurre **SOLO** después de ejecutar `/opsx:archive` con éxito:
tasks done + tests verdes + specs sincronizados. Un change sin archive no está completo aunque el código funcione.

### Reglas de gates (no negociables)

1. **Las dependencias son contratos.** `C-NN` no puede arrancar hasta que todos sus `Dependencias: C-XX` estén en `[x]`. Sin excepción.
2. **Los gates son puertas unidireccionales.** El GATE N habilita los changes listados bajo él en `CHANGES.md`; no se puede saltear ni reordenar.
3. **`[x]` solo después del archive.** Marcar `[x]` antes de que `/opsx:archive` confirme el cierre es un defecto de proceso.
4. **No editar el contenido de un change.** Solo está permitido cambiar `[ ]` → `[x]` en la línea de Estado. El scope, dependencias y governance son inmutables salvo decisión explícita documentada.

### Cómo marcar un change completo

Al finalizar `/opsx:archive C-NN-nombre`, buscar en `CHANGES.md` la línea:
```
- **Estado**: `[ ]` pendiente
```
y cambiarla a:
```
- **Estado**: `[x]` completo
```
Nada más. Ni tocar el scope, ni las dependencias, ni ningún otro campo.

### Preguntas abiertas que bloquean changes

Algunos changes NO deben iniciarse hasta cerrar las preguntas pendientes de `knowledge-base/10_preguntas_abiertas.md`:

| Pregunta | Change bloqueado | Motivo |
|----------|-----------------|--------|
| PA-01 (Materia vs InstanciaDictado) | C-06 `estructura-academica` | Define el modelo de entidades raíz académicas |
| PA-07 (cohortes ↔ carrera) | C-06 `estructura-academica` | Afecta la relación Carrera/Cohorte en el ERD |
| PA-22 / PA-23 (claves Plus, acumulación) | C-18 `liquidaciones-y-honorarios` | Define cómo se calculan y acumulan los plus |
| PA-25 (semántica rol NEXO) | C-18 `liquidaciones-y-honorarios` | Afecta el cálculo diferenciado para docentes NEXO |

### Estado actual y camino crítico

```
C-01 ✓ → C-02 ✓ → C-03 ✓ → C-04 ✓ → C-05 → C-06 → C-07 → C-09 → C-10 → C-11 → C-12
```

- **Total**: 24 changes (`C-01`…`C-24`), 6 fases, 11 gates de paralelismo
- **Completados**: C-01, C-02, C-03, C-04 (`[x]`)
- **Próximo** (GATE 4 desbloqueado): `C-05 audit-log` (artefactos listos, sin implementar)
- **Primer fork** (GATE 4, C-04 ya `[x]`): `C-05 audit-log`, `C-06 estructura-academica` y `C-21 frontend-shell-y-auth` pueden correr en paralelo
- **Plan óptimo**: 3 agentes (Backend Core / Backend Aux / Frontend), detalle completo en `CHANGES.md §Paralelismo`

---

## Reglas Duras (específicas del proyecto)

> Reglas globales ya definidas en `~/.claude/CLAUDE.md` (orquestador, governance, TDD, engram): el proyecto las hereda. Acá viven solo las reglas **específicas de este proyecto** + las universales que el global no cubra.

Estas reglas son **contrato**. Romperlas es un defecto, no una decisión de estilo. Ante conflicto entre la KB y este archivo, prevalecen las reglas duras.

### Generales
1. **No buildear automático.** Nunca ejecutar build/compile/bundle sin pedido explícito del usuario.
2. **No commitear sin pedido explícito.** `git add`/`commit`/`push` SOLO cuando el usuario lo pide. Si estás en la rama default, ramificá antes.
3. **Conventional Commits sin `Co-Authored-By`.** Formato `tipo(scope): mensaje`. Types: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`. Scopes: `auth`, `tenancy`, `users`, `alumnos`, `materias`, `comisiones`, `entregas`, `comunicacion`, `equipos`, `encuentros`, `coloquios`, `liquidaciones`, `auditoria`, `moodle`, `api`, `ui`. JAMÁS agregar atribución a IA ni `Co-Authored-By`.
4. **Tests sin mocks de DB.** Usar base real o contenedor de test (DB efímera). Mockear la base de datos invalida el test — no prueba nada.
5. **Pydantic schemas con `extra='forbid'`.** Todo schema rechaza campos no declarados (`model_config = ConfigDict(extra='forbid')`).
6. **snake_case en Python.** Funciones, variables, columnas de BD, módulos y paquetes.
7. **PascalCase en componentes React.** Nombre del componente y del archivo (`ProductCard.tsx`). Sin `any`, sin class components.

### Seguridad y arquitectura (fundacionales — fallan en code review)
8. **Identidad SIEMPRE desde la sesión** (JWT verificado). JAMÁS desde un parámetro de URL, body, header ni cualquier dato de la petición. Esto define quién es el usuario, sus roles y su tenant. Sin excepciones.
9. **Multi-tenancy row-level.** `tenant_id` en cada tabla; los repositories filtran por tenant **por defecto**. Un query sin scope de tenant es un bug que falla en code review.
10. **RBAC fino `modulo:accion`**, no flags binarios ni superusuario. Cada endpoint declara `require_permission(...)`. **Fail-closed**: sin permiso explícito → 403.
11. **Nunca lógica de negocio en Routers.** Nunca acceso directo a DB desde Services (siempre vía Repository). Flujo unidireccional Routers → Services → Repositories → Models.
12. **Secretos y PII (CBU, DNI) SIEMPRE AES-256.** Passwords con Argon2id. Nunca texto plano.
13. **Soft delete siempre** (auditoría append-only). Nunca hard delete.
14. **Identidad por UUID interno.** El legajo es un atributo de negocio, nunca credencial ni selector de sesión.
15. **≤500 LOC por archivo backend**, componentes React <200 LOC. Una migración Alembic por cambio de schema.
16. **Cobertura mínima**: ≥80% líneas, ≥90% reglas de negocio. Strict TDD definido en `~/.claude/CLAUDE.md`: test que falla → código mínimo → triangulación → refactor.

---

## Flujo de Trabajo

```
1. Leer KB relevante (knowledge-base/) + docs/ARQUITECTURA.md      → entender el dominio
2. Identificar el change en CHANGES.md (C-NN) + verificar gates    → dependencias en [x]
3. Verificar governance del dominio                                → CRÍTICO = propuesta primero
4. /opsx:propose C-NN-nombre                                       → proposal + design + specs + tasks
5. Implementar tasks con las skills del contexto (Strict TDD)      → respetando reglas duras
6. /opsx:archive C-NN-nombre                                       → cierra artefactos, sincroniza specs
7. Marcar [x] en CHANGES.md para C-NN                             → SOLO después del archive exitoso
```

**Detalle paso 2 — cómo leer un change antes de arrancar:**
- Verificar que todos los `Dependencias: C-XX` estén `[x]` en `CHANGES.md`. Si alguno está `[ ]`, ese change no puede arrancar.
- Leer los archivos de `Leer antes:` — son el contrato de dominio. Sin leerlos el agente no tiene contexto suficiente para tomar decisiones correctas.
- Revisar `knowledge-base/10_preguntas_abiertas.md` si el change toca estructura académica (C-06) o liquidaciones (C-18).

**Detalle paso 3 — governance** (niveles definidos en `~/.claude/CLAUDE.md`):
- **CRÍTICO**: describir el cambio planeado y esperar confirmación explícita del usuario antes de escribir una línea de código.
- **MEDIO**: implementar con checkpoints; surfacear decisiones no obvias para revisión antes de continuar.
- **BAJO**: autonomía total si los tests pasan. Reportar en el resumen final.

**Detalle paso 7 — actualización de CHANGES.md:**
En la entrada del change archivado, cambiar únicamente:
`- **Estado**: \`[ ]\` pendiente` → `- **Estado**: \`[x]\` completo`
No editar nada más del archivo.

Aplicá TODAS las reglas duras en cada paso. Ante conflicto entre la KB y este archivo, las reglas duras prevalecen.
