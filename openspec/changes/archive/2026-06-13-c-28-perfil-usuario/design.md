# Design: C-28 — Perfil de Usuario

## Backend (sin cambios)
`GET /api/v1/perfil` → `PerfilResponse` (todos los campos incluidos cuil/dni read-only).
`PATCH /api/v1/perfil` → `PerfilUpdateRequest` (campos editables, extra='forbid').

Campos editables: nombre, apellidos, banco, regional, legajo, legajo_profesional, facturador, cbu, alias_cbu.
Campos read-only (solo se muestran): id, email, cuil, dni.

## Frontend

### menuConfig.ts
`requiredPermission` pasa a `requiredPermission?: string`. Entrada "Mi Perfil" sin este campo.

### Sidebar.tsx
Filtro: `!item.requiredPermission || permissions.includes(item.requiredPermission)`.

### features/perfil/
```
features/perfil/
├── services/perfilService.ts   ← GET + PATCH /api/v1/perfil
├── hooks/usePerfil.ts          ← usePerfilQuery + useUpdatePerfil
└── pages/PerfilPage.tsx        ← formulario completo
```

### PerfilPage layout
- Sección "Datos de cuenta" (read-only): email, cuil, dni.
- Sección "Datos personales" (editable): nombre, apellidos, regional, legajo, legajo_profesional.
- Sección "Datos bancarios" (editable): banco, cbu, alias_cbu.
- Sección "Facturación": checkbox facturador.
- Botón "Guardar cambios" — llama PATCH con solo los campos no vacíos.
- Feedback: mensaje de éxito o error inline.

### Ruta
`/perfil` — dentro del shell autenticado, sin `permission` prop en `<RequireAuth>`.
