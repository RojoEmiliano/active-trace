## Approach

Corrección puntual de tres bugs independientes sin introducir nuevas abstracciones.

### Bug 1 — Permisos RBAC falsos en frontend

**Root cause**: `menuConfig.ts` y `Router.tsx` usaban strings inventados que nunca pasaron por el catálogo real de `permisos` sembrado en `003_rbac.py`. El guard `permissions.includes(item.requiredPermission)` simplemente nunca encontraba match.

**Fix**: Lectura directa de la migración `003_rbac.py` (fuente de verdad) y mapeo uno a uno:

| Antes (falso) | Después (real) |
|---|---|
| `analisis:ver` | `atrasados:ver` |
| `usuarios:ver` | `usuarios:gestionar` |
| `liquidaciones:ver` | `liquidaciones:operar` |
| `comunicaciones:enviar` | `comunicacion:enviar` |
| `liquidaciones:configurar-salarios` | `liquidaciones:operar` |

Ítems sin ruta real (`/alumnos`, `/materias`, `/comisiones`, `/equipos`, `/comunicaciones`) eliminados del menú.

### Bug 2 — UUIDs crudos en EquiposPage

**Root cause**: `GET /api/v1/equipos/` devolvía `AsignacionRead` (solo UUIDs). La página renderizaba `a.usuario_id`, `a.rol_id`, `a.materia_id` directamente.

**Fix**: JOIN en el repositorio con labels explícitos. SQLAlchemy 2.0 deduplica columnas con el mismo nombre (`nombre` aparece en `usuarios`, `roles` y `materia`); los labels `u_nombre`, `u_apellidos`, `r_nombre`, `m_nombre` evitan la deduplicación. Acceso posicional `row[0..4]` en lugar de por nombre.

Nuevo schema `AsignacionConNombres` extiende los campos sin romper `AsignacionRead` existente. El endpoint `GET /api/v1/equipos/` devuelve el schema enriquecido; el resto de endpoints de asignaciones no se modifica.

### Bug 3 — Sesión volátil en F5

**Root cause**: `_accessToken` y `_refreshToken` eran variables de módulo JS. Cada recarga destruye el módulo y las variables vuelven a `null`.

**Fix**: `sessionStorage` como store. `setTokens`/`clearTokens`/`getAccessToken`/`getRefreshToken` leen y escriben `sessionStorage.getItem/setItem/removeItem`. El estado de React (`user`) también se perdía en F5; se resuelve con un `useEffect` en `SessionProvider` que en el mount llama a `getCurrentUser()` si hay token en storage, y setea el perfil. `isLoading` arranca en `true` para que `RequireAuth` muestre spinner en lugar de redirigir al login antes de que termine la rehidratación.

## Key Decisions

- **No `localStorage`**: `sessionStorage` es el mínimo cambio aceptable. `localStorage` persiste entre sesiones de browser lo que aumenta la superficie de ataque XSS innecesariamente.
- **`AsignacionConNombres` separado de `AsignacionRead`**: no se rompe el contrato existente. Los endpoints de creación/modificación siguen devolviendo `AsignacionRead` sin join.
- **Labels explícitos + acceso posicional**: más explícito que alias de ORM y no depende de que SQLAlchemy resuelva colisiones de nombres de forma consistente entre versiones.
- **Rebuild requerido**: la imagen Docker no monta el código fuente como volumen. Todo cambio de código backend requiere `docker compose build api && docker compose up -d api`.
