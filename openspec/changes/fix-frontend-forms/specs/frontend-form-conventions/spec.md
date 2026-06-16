## ADDED Requirements

### Requirement: Formularios con React Hook Form + Zod
Todo formulario en el frontend SHALL usar `useForm<T>({ resolver: zodResolver(schema) })` donde `schema` es un objeto Zod. Se PROHÍBE usar `useState` para almacenar valores de campos de formulario.

#### Scenario: Creación de usuario con validación Zod
- **WHEN** el usuario deja el campo email vacío y envía el formulario de creación de usuario
- **THEN** el sistema muestra el error "Email inválido" debajo del campo sin hacer ninguna llamada a la API

#### Scenario: Creación de usuario con datos válidos
- **WHEN** el usuario completa todos los campos requeridos con datos válidos y envía el formulario
- **THEN** el sistema llama a la mutación de creación y cierra el formulario al recibir respuesta exitosa

#### Scenario: Edición de usuario con validación Zod
- **WHEN** el usuario borra el nombre en el formulario de edición y intenta guardar
- **THEN** el sistema muestra "Nombre requerido" sin llamar a la API

---

### Requirement: Componentes de formulario < 200 LOC
Cada componente React SHALL tener menos de 200 líneas de código. Si un componente supera ese límite, los formularios SHALL ser extraídos a componentes independientes en `features/{name}/components/`.

#### Scenario: UsuariosPage después del refactor
- **WHEN** se renderiza `UsuariosPage`
- **THEN** el componente solo contiene la tabla de listado y la lógica de apertura de modales; los formularios de creación y edición son componentes separados (`CrearUsuarioForm`, `EditarUsuarioForm`)

---

### Requirement: Selector de usuarios para asignación masiva
La página `AsignacionMasivaPage` SHALL mostrar un selector multiselect de usuarios que llene el campo `usuario_ids` del formulario. El selector SHALL mostrar nombre, apellido y email de cada usuario disponible.

#### Scenario: Botón deshabilitado sin usuarios seleccionados
- **WHEN** el usuario accede a la página de asignación masiva y no ha seleccionado ningún usuario
- **THEN** el botón "Confirmar" está deshabilitado

#### Scenario: Submit con usuarios seleccionados
- **WHEN** el usuario selecciona al menos un usuario y completa los demás campos requeridos
- **THEN** el botón "Confirmar" se habilita y al hacer click envía `usuario_ids` como array no vacío de UUIDs
