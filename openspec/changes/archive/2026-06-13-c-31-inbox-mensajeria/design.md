# Design: C-31 — Inbox / Mensajería Interna

## Decisiones

1. **Layout dos paneles**: lista de hilos (240px izquierda) + conversación (flex derecha). En mobile se oculta el panel izquierdo cuando hay hilo seleccionado.
2. **Sin permiso requerido**: idéntico a Perfil — `RequireAuth` sin `permission` prop, sin `requiredPermission` en menuConfig.
3. **Destinatarios**: si el usuario tiene `usuarios:gestionar`, se muestra un `<select multiple>` con la lista de usuarios del admin hook. Si no, campo de texto UUID para pegar IDs.
4. **Autoría de mensajes**: comparar `autor_id === session.userId` para mostrar "Yo" vs UUID truncado.
5. **Marcar como leído**: al seleccionar un hilo, marcar los mensajes no leídos del usuario actual (`leido_at === null && autor_id !== session.userId`).
6. **Polling**: no se implementa polling automático — el usuario refresca manualmente (botón Actualizar).

## Estructura de archivos

```
features/inbox/
  services/inboxService.ts
  hooks/useInbox.ts
  pages/InboxPage.tsx
```
