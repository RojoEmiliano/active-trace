## 1. Preparación y verificación de dependencias

- [ ] 1.1 Verificar con grep que ningún archivo externo importe `NuevoUsuarioForm` o `EditUsuarioForm` desde `UsuariosPage.tsx`
- [ ] 1.2 Verificar que `useConvocatorias()` existe en `features/coordinacion/coloquios/` o ruta equivalente
- [ ] 1.3 Verificar que `useUsuariosAdmin()` existe en `features/admin/`

## 2. UsuariosPage — extracción de CrearUsuarioForm

- [ ] 2.1 Crear `frontend/src/features/admin/components/CrearUsuarioForm.tsx` con schema Zod `nuevoUsuarioSchema` (nombre, apellido, email, password, rol_id)
- [ ] 2.2 Implementar `useForm<NuevoUsuarioForm>({ resolver: zodResolver(nuevoUsuarioSchema) })` en `CrearUsuarioForm`
- [ ] 2.3 Conectar el `onSubmit` de `CrearUsuarioForm` a la mutación de creación recibida por prop
- [ ] 2.4 Mostrar errores de validación Zod inline debajo de cada campo
- [ ] 2.5 Verificar que `CrearUsuarioForm.tsx` tiene menos de 200 LOC

## 3. UsuariosPage — extracción de EditarUsuarioForm

- [ ] 3.1 Crear `frontend/src/features/admin/components/EditarUsuarioForm.tsx` con schema Zod `editUsuarioSchema` (nombre, apellido, email)
- [ ] 3.2 Implementar `useForm<EditUsuarioForm>({ resolver: zodResolver(editUsuarioSchema), defaultValues: usuario })` en `EditarUsuarioForm`
- [ ] 3.3 Conectar el `onSubmit` de `EditarUsuarioForm` a la mutación de edición recibida por prop
- [ ] 3.4 Mostrar errores de validación Zod inline debajo de cada campo
- [ ] 3.5 Verificar que `EditarUsuarioForm.tsx` tiene menos de 200 LOC

## 4. UsuariosPage — refactor de la página

- [ ] 4.1 Eliminar los forms inline de `UsuariosPage.tsx` y reemplazarlos por `<CrearUsuarioForm>` y `<EditarUsuarioForm>`
- [ ] 4.2 Eliminar los `useState` de campos de formulario en `UsuariosPage.tsx`; conservar solo estado de apertura de modales
- [ ] 4.3 Verificar que `UsuariosPage.tsx` tiene menos de 200 LOC tras el refactor

## 5. ColoquiosAlumnoPage — migración a RHF + selector de convocatorias

- [ ] 5.1 Definir `reservaSchema` con campos `evaluacion_id` (uuid) y `fechahora` (string no vacío)
- [ ] 5.2 Reemplazar `useState` del formulario de reserva por `useForm<ReservaForm>({ resolver: zodResolver(reservaSchema) })`
- [ ] 5.3 Agregar llamada a `useConvocatorias()` para obtener la lista de convocatorias disponibles
- [ ] 5.4 Reemplazar el input de UUID libre por `<select>` nativo con `{...register('evaluacion_id')}` y `<option>` por cada convocatoria
- [ ] 5.5 Mostrar mensaje informativo y deshabilitar el botón de reserva cuando la lista de convocatorias está vacía
- [ ] 5.6 Mostrar errores de validación Zod inline para cada campo del formulario

## 6. AsignacionMasivaPage — multiselect de usuarios

- [ ] 6.1 Agregar llamada a `useUsuariosAdmin()` para obtener la lista de usuarios disponibles
- [ ] 6.2 Agregar `<select multiple>` nativo mostrando `nombre apellido — email` por cada usuario
- [ ] 6.3 Implementar handler `onChange` que mapea `HTMLOptionElement` seleccionados a array de UUIDs y llama `setValue('usuario_ids', [...])`
- [ ] 6.4 Deshabilitar el botón "Confirmar" cuando `usuario_ids` está vacío (validación RHF/Zod)

## 7. Tests de componente (Strict TDD)

- [ ] 7.1 Test `CrearUsuarioForm`: email vacío → muestra "Email inválido", no llama a la mutación
- [ ] 7.2 Test `CrearUsuarioForm`: datos válidos → llama a la mutación y cierra el formulario
- [ ] 7.3 Test `EditarUsuarioForm`: nombre borrado → muestra "Nombre requerido", no llama a la mutación
- [ ] 7.4 Test `ColoquiosAlumnoPage`: sin convocatorias → muestra mensaje informativo, botón deshabilitado
- [ ] 7.5 Test `ColoquiosAlumnoPage`: convocatorias disponibles → `<select>` visible, sin input de texto libre de UUID
- [ ] 7.6 Test `AsignacionMasivaPage`: sin usuarios seleccionados → botón "Confirmar" deshabilitado
- [ ] 7.7 Test `AsignacionMasivaPage`: usuarios seleccionados → submit envía `usuario_ids` como array no vacío de UUIDs

## 8. Verificación final

- [ ] 8.1 Confirmar con grep que no existe ningún `useState` para campos de formulario en los tres archivos modificados
- [ ] 8.2 Confirmar que `UsuariosPage.tsx`, `CrearUsuarioForm.tsx` y `EditarUsuarioForm.tsx` tienen cada uno < 200 LOC
- [ ] 8.3 Ejecutar suite de tests de frontend y verificar que todos los tests nuevos pasan
