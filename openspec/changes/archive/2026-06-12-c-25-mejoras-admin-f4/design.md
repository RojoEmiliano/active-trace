# Design: C-25 — mejoras-admin-f4

## Decisiones técnicas

### Backend — require_any_permission
Se agregó el helper `require_any_permission(*permisos)` en `app/core/permissions.py`. Implementa lógica OR: el usuario necesita al menos uno de los permisos listados. Se aplicó en:
- `GET /api/v1/admin/usuarios/` → `["usuarios:gestionar", "facturas:gestionar", "liquidaciones:operar"]`
- `GET /api/v1/admin/cohortes/` y `GET /api/v1/admin/cohortes/{id}` → permisos multi-rol

### Backend — fix session.refresh sobre Pydantic
Los servicios de liquidaciones y facturas devuelven objetos Pydantic (`LiquidacionOut`, `FacturaOut`), no ORM. Los routers incorrectamente llamaban `await session.refresh(result)` después del commit, causando `sqlalchemy.orm.exc.UnmappedInstanceError`. Fix: eliminar todas esas llamadas de los routers afectados.

### Frontend — flujo crear usuario
`POST /api/v1/admin/usuarios/` recibe `UsuarioCreate` con email + password obligatorios y resto opcional. El formulario solo envía los campos no vacíos para no pisar nulls intencionales.

### Frontend — flujo editar usuario
Al clickear "Editar" se hace `GET /api/v1/admin/usuarios/{id}` para cargar todos los campos (incluyendo banco, CBU, CUIL que no vienen en el listado). El formulario se pre-llena via `useEffect` cuando llegan los datos. El PATCH solo envía campos con valor (no envía strings vacíos).

### Frontend — toggle facturador
Reutiliza el mismo endpoint `PATCH /api/v1/admin/usuarios/{id}` con `{ facturador: bool }`. Hook separado `useUpdateUsuarioFacturador` para aislar el estado de carga del toggle de estado.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/app/core/permissions.py` | `require_any_permission` helper |
| `backend/app/api/v1/routers/admin/usuarios.py` | `require_any_permission` en listar |
| `backend/app/api/v1/routers/admin/cohortes.py` | `require_any_permission` en listar/obtener |
| `backend/app/api/v1/routers/liquidaciones.py` | Eliminar `session.refresh` sobre Pydantic |
| `backend/app/api/v1/routers/facturas.py` | Eliminar `session.refresh` sobre Pydantic |
| `frontend/.../usuarioAdminService.ts` | `postUsuario`, `getUsuarioById`, `patchUsuario`, `patchUsuarioFacturador` |
| `frontend/.../useAdmin.ts` | `useCreateUsuario`, `useUsuarioAdminById`, `useUpdateUsuario`, `useUpdateUsuarioFacturador` |
| `frontend/.../UsuariosPage.tsx` | Formularios crear/editar, toggle facturador |
| `frontend/.../FacturasPage.tsx` | Dropdown filtrado, botón volver, error display |
| `frontend/.../GrillaSalarialPage.tsx` | Botón volver |
| `frontend/.../HistorialPage.tsx` | Botón volver |
| `frontend/.../LiquidacionesPage.tsx` | Error display calcular/cerrar |
