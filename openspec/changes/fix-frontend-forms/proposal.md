## Why

Tres componentes del frontend violan las convenciones del proyecto: usan `useState` para manejar formularios en lugar de React Hook Form + Zod, superan el límite de 200 LOC, y exponen primitivos de datos (UUID) directamente en la UI. Estas violaciones degradan la mantenibilidad, impiden validación declarativa consistente y producen bugs silenciosos (envío de `usuario_ids: []` siempre vacío). Se resuelven ahora porque los tres cambios son refactors puros de UI sin impacto en contratos de API.

## What Changes

- **`UsuariosPage.tsx`** (391 LOC → < 200 LOC): extraer dos formularios (`CrearUsuarioForm`, `EditarUsuarioForm`) a componentes independientes en `features/admin/components/`, cada uno con su schema Zod y `useForm`. El componente página queda solo con la tabla + lógica de listado.
- **`ColoquiosAlumnoPage.tsx`**: eliminar `useState` para el formulario de reserva; reemplazar input de UUID crudo por selector de convocatorias disponibles (via `useConvocatorias()`); migrar a `useForm<ReservaForm>({ resolver: zodResolver(reservaSchema) })`.
- **`AsignacionMasivaPage.tsx`**: agregar selector multiselect de usuarios (via `useUsuariosAdmin()`) que llene el campo `usuario_ids` en el form existente. Actualmente ese campo siempre se envía como `[]`, causando 422 o asignación vacía.

## Capabilities

### New Capabilities

- `frontend-form-conventions`: Establece y corrige la implementación del patrón React Hook Form + Zod para formularios en el frontend. Cubre validación declarativa, extracción de componentes form, y control UI para campos de selección múltiple.

### Modified Capabilities

- `coloquios-reservas`: El flujo de reserva del alumno cambia de input de UUID a selector de convocatorias disponibles. Cambia el contrato de UX (no el contrato de API).

## Impact

- **Archivos modificados**: `frontend/src/features/admin/pages/UsuariosPage.tsx`, `frontend/src/features/coloquios/pages/ColoquiosAlumnoPage.tsx`, `frontend/src/features/coordinacion/equipos/pages/AsignacionMasivaPage.tsx`
- **Archivos nuevos**: `frontend/src/features/admin/components/CrearUsuarioForm.tsx`, `frontend/src/features/admin/components/EditarUsuarioForm.tsx`
- **Hooks reutilizados** (ya existen, no se crean): `useConvocatorias()` en `features/coordinacion/coloquios/`, `useUsuariosAdmin()` en `features/admin/`
- **Sin cambio de API**: ningún endpoint, schema Pydantic ni migración se modifica
- **Sin cambio de tests de backend**: solo se agregan tests de componentes frontend
