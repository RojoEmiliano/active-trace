## Context

El frontend de activia-trace usa React 19 + TypeScript con React Hook Form + Zod como convención para formularios. Tres páginas violaban esta convención simultáneamente, acumulando deuda técnica: `UsuariosPage` con 391 LOC y `useState` para dos formularios; `ColoquiosAlumnoPage` con input de UUID crudo; y `AsignacionMasivaPage` con un campo `usuario_ids` nunca poblado. Los hooks de datos (`useConvocatorias`, `useUsuariosAdmin`) ya existen — no hay que crearlos.

## Goals / Non-Goals

**Goals:**
- Migrar los tres formularios a React Hook Form + Zod con validación declarativa
- Reducir `UsuariosPage.tsx` a < 200 LOC extrayendo dos componentes form
- Reemplazar input de UUID en `ColoquiosAlumnoPage` por selector de convocatorias disponibles
- Agregar multiselect de usuarios en `AsignacionMasivaPage` que llene `usuario_ids`
- Agregar tests de componente para los tres cambios (Strict TDD)

**Non-Goals:**
- Cambiar contratos de API (ningún endpoint se modifica)
- Crear nuevos hooks de datos
- Modificar lógica de backend
- Cambiar estilos globales o el design system

## Decisions

### D-01: Extracción de forms de UsuariosPage a componentes independientes

**Decisión**: Crear `CrearUsuarioForm.tsx` y `EditarUsuarioForm.tsx` en `features/admin/components/`.

**Alternativa considerada**: mantener los forms inline en `UsuariosPage` y solo migrar a `useForm`. Descartada porque no resuelve la violación de 200 LOC (391 líneas con dos forms inline siempre excede el límite).

**Rationale**: Un componente por responsabilidad. `UsuariosPage` maneja listado y coordinación; los forms son unidades cohesivas independientes. Los schemas Zod se definen en el archivo del componente que los usa, no en un archivo de schemas compartido (YAGNI — solo se usan en esos componentes).

### D-02: Schema Zod para CrearUsuarioForm

```typescript
const nuevoUsuarioSchema = z.object({
  nombre: z.string().min(1, 'Nombre requerido'),
  apellido: z.string().min(1, 'Apellido requerido'),
  email: z.string().email('Email inválido'),
  password: z.string().min(8, 'Mínimo 8 caracteres'),
  rol_id: z.string().uuid('Rol requerido'),
})
type NuevoUsuarioForm = z.infer<typeof nuevoUsuarioSchema>
```

### D-03: Schema Zod para EditarUsuarioForm

```typescript
const editUsuarioSchema = z.object({
  nombre: z.string().min(1, 'Nombre requerido'),
  apellido: z.string().min(1, 'Apellido requerido'),
  email: z.string().email('Email inválido'),
})
type EditUsuarioForm = z.infer<typeof editUsuarioSchema>
```

### D-04: Selector de convocatorias en ColoquiosAlumnoPage

**Decisión**: Usar `<select>` nativo (Tailwind styled) poblado con `useConvocatorias()`. El campo `evaluacion_id` del form se llena con `value` del select.

**Alternativa considerada**: Cards de convocatorias clickeables. Descartada por complejidad innecesaria para el scope de este fix.

**Schema**:
```typescript
const reservaSchema = z.object({
  evaluacion_id: z.string().uuid('Seleccionar una convocatoria'),
  fechahora: z.string().min(1, 'Fecha requerida'),
})
type ReservaForm = z.infer<typeof reservaSchema>
```

### D-05: Multiselect de usuarios en AsignacionMasivaPage

**Decisión**: Usar `<select multiple>` nativo con `useUsuariosAdmin()`. Mostrar `nombre apellido — email` en cada `<option>`. El handler `onChange` mapea los `HTMLOptionElement` seleccionados a un array de UUIDs y llama `setValue('usuario_ids', [...])`.

**Alternativa considerada**: Librería de multiselect (react-select, downshift). Descartada: dependencia externa innecesaria; el `<select multiple>` nativo es suficiente para la pantalla de coordinadores. Si el volumen de usuarios creciera, se puede reemplazar sin cambiar el schema.

**Rationale**: Usa `setValue` de `useForm` para mantener el campo `usuario_ids` bajo el control de RHF y que las validaciones y el submit funcionen correctamente.

## Risks / Trade-offs

- **Ruptura del tipo `NuevoUsuarioForm` existente** → Los tipos `NuevoUsuarioForm` y `EditUsuarioForm` que hoy se definen con interfaces manuales en `UsuariosPage` se reemplazan por `z.infer<typeof schema>`. Cualquier otro componente que importe esos tipos desde `UsuariosPage` debe actualizar su import. Mitigación: verificar con grep antes de eliminar las definiciones.

- **`useConvocatorias()` puede devolver lista vacía** → Si no hay convocatorias disponibles para el alumno, el `<select>` estará vacío. El botón Confirmar debe estar deshabilitado cuando `evaluacion_id` es inválido (Zod lo garantiza). Mitigación: mostrar mensaje informativo cuando la lista está vacía.

- **`<select multiple>` UX en mobile** → El comportamiento de selección múltiple nativa es torpe en touch. Aceptado como trade-off por scope BAJO de este change; un multiselect custom queda como mejora futura.
