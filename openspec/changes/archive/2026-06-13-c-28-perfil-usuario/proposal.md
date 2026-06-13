# Proposal: C-28 — Perfil de Usuario

## Qué
Página **Mi Perfil** que permite a cualquier usuario autenticado ver y editar sus propios datos de perfil: nombre, apellidos, banco, regional, legajo, CBU, alias CBU y el flag de facturador.

## Por qué
Es la funcionalidad más básica de UX: el usuario necesita completar sus datos para que el módulo de liquidaciones y comunicaciones funcione correctamente. Sin CBU un PROFESOR no puede cobrar. Sin nombre/apellidos el sistema muestra UUIDs.

## Qué incluye
1. **`menuConfig.ts`** — `requiredPermission` pasa a ser opcional (`requiredPermission?: string`). Si está ausente, el ítem se muestra a todo usuario autenticado.
2. **`Sidebar.tsx`** — filtro actualizado para manejar permiso ausente.
3. **`PerfilPage.tsx`** — formulario con datos read-only (email, cuil, dni) y campos editables. Llama a `GET /api/v1/perfil` para cargar y `PATCH /api/v1/perfil` para guardar.
4. **Servicio y hooks** en `features/perfil/`.
5. **Router** — ruta `/perfil` sin guard de permiso (solo auth).
6. **Menú** — entrada "Mi Perfil" sin `requiredPermission` (visible para todos).

## Qué NO incluye
- Cambio de contraseña (flujo separado, usa el endpoint de recovery).
- Edición de cuil/dni/email (read-only por diseño del backend).
