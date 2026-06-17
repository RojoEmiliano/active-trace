## MODIFIED Requirements

### Requirement: Layout principal con menú adaptado a permisos
El sistema SHALL renderizar un layout principal (sidebar + topbar + área de contenido) para todas las rutas autenticadas. El menú lateral SHALL mostrar únicamente los ítems para los que el usuario tiene al menos un permiso en el módulo correspondiente. Los ítems del menú que el usuario no puede acceder no SHALL mostrarse (ocultos, no deshabilitados). La sesión del usuario (nombre, rol) SHALL mostrarse en la topbar. El menú global NO SHALL contener ítems cuya ruta requiera parámetros de contexto que no están disponibles globalmente; esos accesos SHALL exponerse mediante navegación contextual dentro de la página correspondiente.

#### Scenario: Ítems de menú filtrados por permisos
- **WHEN** el usuario tiene permisos solo para módulos X e Y
- **THEN** el menú lateral muestra únicamente los ítems de X e Y; el resto no aparece en el DOM

#### Scenario: Información de sesión visible en topbar
- **WHEN** el usuario está autenticado
- **THEN** la topbar muestra el nombre del usuario y su rol principal

#### Scenario: Menú global no contiene rutas que requieren parámetros de contexto
- **WHEN** se audita `menuConfig.ts`
- **THEN** ningún ítem apunta a una ruta que requiere parámetros dinámicos (`/:cohorteId`, `/:materiaId`, etc.) que no sean resolubles globalmente

#### Scenario: Acceso a Ranking desde contexto de comisión
- **WHEN** el usuario está en una página de comisión con `cohorteId` y `materiaId` conocidos
- **THEN** existe un botón o link que navega a `/comision/:cohorteId/:materiaId/ranking` construyendo la URL con los parámetros del contexto

#### Scenario: Acceso a Notas Finales desde contexto de comisión
- **WHEN** el usuario está en una página de comisión con `cohorteId` y `materiaId` conocidos
- **THEN** existe un botón o link que navega a `/comision/:cohorteId/:materiaId/notas-finales` construyendo la URL con los parámetros del contexto

## ADDED Requirements

### Requirement: Modal de confirmación para operaciones destructivas
El sistema SHALL proveer un componente `ConfirmModal` en `frontend/src/shared/components/ConfirmModal.tsx` para confirmar operaciones irreversibles. El modal SHALL mostrar un título, una descripción con las consecuencias de la acción, un botón de cancelación y un botón de confirmación. Cuando la operación es destructiva (`isDestructive=true`), el botón de confirmación SHALL tener estilo visual de peligro (rojo). El modal SHALL ser accesible: focus trapping, cierre con Escape, y aria-labels correctos.

#### Scenario: Modal se abre ante operación irreversible
- **WHEN** el usuario inicia una operación marcada como irreversible (ej. cerrar período)
- **THEN** se muestra el `ConfirmModal` con título, descripción de consecuencias y botones de cancelar/confirmar

#### Scenario: Cancelar no ejecuta la operación
- **WHEN** el usuario hace click en "Cancelar" o presiona Escape en el modal
- **THEN** el modal se cierra y la operación no se ejecuta

#### Scenario: Confirmar ejecuta la operación
- **WHEN** el usuario hace click en el botón de confirmación destructiva
- **THEN** el modal se cierra y la operación se ejecuta

#### Scenario: Botón destructivo tiene estilo de peligro
- **WHEN** `isDestructive=true` en el modal
- **THEN** el botón de confirmación tiene clases Tailwind de color rojo (bg-red-600 o equivalente del design system)
