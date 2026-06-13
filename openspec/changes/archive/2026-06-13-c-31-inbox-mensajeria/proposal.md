# Proposal: C-31 — Inbox / Mensajería Interna

## Qué
Página **Inbox** con lista de hilos de conversación y vista de mensajes. Todo usuario autenticado puede ver su bandeja, responder y crear nuevos hilos.

## Por qué
La mensajería interna es el canal de comunicación entre docentes y coordinadores. Sin esta página los usuarios no tienen forma de comunicarse dentro del sistema.

## Qué incluye
- features/inbox/ con servicio, hooks y InboxPage
- Layout de dos paneles: lista de hilos (izquierda) y conversación (derecha)
- "Nuevo hilo" para usuarios con acceso a la lista de usuarios (usuarios:gestionar)
- Ruta /inbox y entrada de menú sin permiso (visible para todos)
