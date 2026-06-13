# Spec: Perfil de Usuario

## SC-01: Ver perfil propio
- DADO cualquier usuario autenticado
- CUANDO accede a `/perfil`
- ENTONCES ve sus datos actuales (email, nombre, apellidos, etc.)

## SC-02: Editar datos personales
- DADO un usuario en `/perfil`
- CUANDO modifica nombre/apellidos y guarda
- ENTONCES el PATCH se envía y el formulario refleja los nuevos valores

## SC-03: Datos read-only no son editables
- DADO el formulario de perfil
- ENTONCES email, cuil y dni se muestran como texto (sin input)

## SC-04: Visible desde el menú para cualquier rol
- DADO un usuario con cualquier rol (ALUMNO, PROFESOR, FINANZAS, etc.)
- ENTONCES ve "Mi Perfil" en el menú lateral

## SC-05: Error de validación
- DADO que el PATCH falla con 422
- ENTONCES se muestra el mensaje de error inline sin perder los datos del form
