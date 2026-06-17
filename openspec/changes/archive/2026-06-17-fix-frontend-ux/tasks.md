## 1. Dead code — eliminar `refreshToken()` de `authService.ts`

- [ ] 1.1 Buscar globalmente todas las referencias a `refreshToken` en `frontend/src/` y confirmar que no hay consumidores activos
- [ ] 1.2 Eliminar la función `refreshToken()` (aprox. línea 44) de `frontend/src/features/auth/services/authService.ts`
- [ ] 1.3 Verificar que el build TypeScript no arroja errores tras la eliminación

## 2. Rutas rotas — eliminar ítems de menú global sin contexto

- [ ] 2.1 Eliminar las entradas "Ranking" y "Notas Finales" (aprox. líneas 88-97) de `frontend/src/shared/config/menuConfig.ts`
- [ ] 2.2 Verificar que ningún otro ítem de `menuConfig.ts` apunta a rutas que requieran parámetros dinámicos no resolubles globalmente

## 3. Navegación contextual — acceso a Ranking y Notas Finales desde comisión

- [ ] 3.1 Localizar `TablaAtrasadosPage` (u otra página de comisión apropiada) donde `cohorteId` y `materiaId` están disponibles en contexto
- [ ] 3.2 Agregar botón/link que construya y navegue a `/comision/:cohorteId/:materiaId/ranking` usando los parámetros del contexto de la página
- [ ] 3.3 Agregar botón/link que construya y navegue a `/comision/:cohorteId/:materiaId/notas-finales` usando los parámetros del contexto de la página

## 4. Fix MSW — corregir URL del handler de auditoría

- [ ] 4.1 Localizar el handler de auditoría en `frontend/src/mocks/handlers.ts` (aprox. línea 743)
- [ ] 4.2 Cambiar la URL interceptada de `/api/v1/auditoria` a `/api/v1/auditoria/log`
- [ ] 4.3 Verificar que no existe ningún otro handler que deba cubrir la URL antigua `/api/v1/auditoria`

## 5. Error state — `AuditoriaPage.tsx`

- [ ] 5.1 Desestructurar `isError` e `refetch` del hook `useAuditoriaLog` en `frontend/src/features/auditoria/pages/AuditoriaPage.tsx`
- [ ] 5.2 Renderizar bloque de error state (mensaje descriptivo + botón "Reintentar" que llama `refetch()`) cuando `isError === true`, siguiendo el patrón de `TablaAtrasadosPage`
- [ ] 5.3 Escribir/actualizar test: cuando el handler MSW responde 500, `AuditoriaPage` renderiza el mensaje de error y el botón "Reintentar" (no tabla vacía)
- [ ] 5.4 Escribir/actualizar test: cuando el handler MSW responde 403, `AuditoriaPage` renderiza el error state
- [ ] 5.5 Escribir/actualizar test: click en "Reintentar" invoca `refetch`

## 6. Error state — `ColoquiosPage.tsx`

- [ ] 6.1 Desestructurar `isError` e `refetch` del hook correspondiente en `frontend/src/features/coloquios/pages/ColoquiosPage.tsx` (aprox. línea 17)
- [ ] 6.2 Renderizar bloque de error state (mensaje descriptivo + botón "Reintentar") cuando `isError === true`, replicando el patrón de `TablaAtrasadosPage`
- [ ] 6.3 Escribir/actualizar test: cuando la API responde con error, `ColoquiosPage` muestra el error state (no tabla vacía)

## 7. Fix rendimiento — eliminar doble `JSON.stringify` en `AuditoriaPage.tsx`

- [ ] 7.1 Extraer `const detalleStr = JSON.stringify(log.detalle)` como variable local en el render de cada fila (aprox. líneas 105-106 de `AuditoriaPage.tsx`)
- [ ] 7.2 Reemplazar las dos invocaciones de `JSON.stringify(log.detalle)` en esa fila por `detalleStr`

## 8. Componente compartido — `ConfirmModal`

- [ ] 8.1 Crear `frontend/src/shared/components/ConfirmModal.tsx` con props: `isOpen`, `onClose`, `onConfirm`, `title`, `description`, `confirmLabel` (default: "Confirmar"), `isDestructive` (default: false)
- [ ] 8.2 Implementar focus trapping, cierre con Escape y aria-labels correctos (accesibilidad)
- [ ] 8.3 Cuando `isDestructive=true`, aplicar clases Tailwind de peligro al botón de confirmación (ej. `bg-red-600 hover:bg-red-700`)
- [ ] 8.4 Escribir tests: modal se abre, cancelar cierra sin ejecutar, confirmar ejecuta la acción, Escape cierra, botón destructivo tiene clase roja

## 9. Reemplazar `window.confirm()` — `LiquidacionesPage.tsx`

- [ ] 9.1 Agregar estado local `confirmModalState` (o similar) para controlar apertura del `ConfirmModal` en `frontend/src/features/liquidaciones/pages/LiquidacionesPage.tsx`
- [ ] 9.2 Reemplazar el `window.confirm()` (aprox. línea 35) por apertura del `ConfirmModal` con título, descripción de consecuencias y `isDestructive=true`
- [ ] 9.3 Verificar que la operación irreversible solo se ejecuta al confirmar en el modal (no al cancelar)

## 10. Reemplazar `window.confirm()` — `FacturasPage.tsx`

- [ ] 10.1 Agregar estado local para controlar apertura del `ConfirmModal` en `frontend/src/features/facturas/pages/FacturasPage.tsx`
- [ ] 10.2 Reemplazar el primer `window.confirm()` (aprox. línea 47) por apertura del `ConfirmModal` con `isDestructive=true`
- [ ] 10.3 Reemplazar el segundo `window.confirm()` (aprox. línea 53) por apertura del `ConfirmModal` con `isDestructive=true`
- [ ] 10.4 Verificar que cada operación solo se ejecuta al confirmar en el modal correspondiente

## 11. Verificación final

- [ ] 11.1 Ejecutar la suite de tests del frontend y confirmar que todos los tests pasan (incluyendo los reescritos para el handler MSW corregido)
- [ ] 11.2 Verificar que no quedan referencias a `window.confirm()` ni a `window.alert()` en los archivos modificados
- [ ] 11.3 Verificar que el build TypeScript (`tsc --noEmit`) no arroja errores
