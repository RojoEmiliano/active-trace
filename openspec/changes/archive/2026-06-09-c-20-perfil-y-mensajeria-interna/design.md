## Context

El modelo `Usuario` ya contiene todos los campos necesarios para el perfil (nombre, apellidos, banco, CBU, alias_cbu, regional, facturador) con cifrado AES-256-GCM via `EncryptedString`. C-03 y C-07 ya establecieron la auth (JWT) y los campos de identidad respectivamente. Solo falta exponer los endpoints y la lógica de perfil propio.

La mensajería interna es nueva: el sistema tiene comunicaciones salientes a alumnos (E21), pero no un inbox interno entre usuarios del tenant. Se agregan tres tablas (`hilos_mensaje`, `mensajes_internos`, `participantes_hilo`) con una migración Alembic.

## Goals / Non-Goals

**Goals:**
- Exponer `GET /api/perfil` y `PATCH /api/perfil` para que cualquier usuario autenticado vea y actualice sus datos editables.
- Implementar la bandeja interna: hilos entre usuarios del tenant con marcado de lectura por mensaje.
- Mantener CUIL estrictamente de solo lectura (never writable via perfil endpoint).
- Cumplir row-level tenancy: todos los queries de inbox filtran por `tenant_id` del JWT.
- Soft delete en hilos y mensajes para auditoría.

**Non-Goals:**
- Cierre de sesión (F11.3): ya implementado en C-03; no hay trabajo nuevo.
- Notificaciones push o WebSocket (el inbox es pull — el cliente consulta).
- Adjuntos en mensajes: texto plano únicamente.
- Paginación avanzada (cursor-based): offset/limit simple es suficiente para el MVP.

## Decisions

### D1: Perfil como subconjunto del modelo Usuario existente

**Decision**: No se crea una tabla nueva para el perfil. Los campos editables son directamente los del modelo `Usuario`. El endpoint `PATCH /api/perfil` actualiza el registro del usuario autenticado usando el `user_id` del JWT.

**Rationale**: El modelo ya tiene los campos necesarios con el cifrado correcto. Crear una tabla separada introduciría duplicación y problemas de sincronización.

**Alternativa descartada**: tabla `PerfilExtendido` (1:1 con Usuario) — innecesaria dado que los campos ya existen en `usuarios`.

### D2: Campos de solo lectura excluidos del schema de update

**Decision**: `cuil`, `dni` y `email` se exponen en `GET /api/perfil` pero se excluyen del schema `PerfilUpdateRequest`. La validación de `extra='forbid'` rechaza cualquier intento de pasarlos en el body del PATCH.

**Rationale**: Regla de negocio explícita (F11.1 KB) y regla de seguridad: el CUIL/CUIT es un identificador fiscal que nunca debe ser modificable por el propio usuario. El email requiere un flujo de verificación propio (no en scope aquí).

### D3: Tres tablas para mensajería (hilo, mensaje, participante)

**Decision**: 
- `HiloMensaje`: el hilo con asunto, creador y flag de cerrado.
- `MensajeInterno`: cada mensaje dentro del hilo con cuerpo, autor y `leido_at` nullable.
- `ParticipanteHilo`: tabla de relación N:N entre hilos y usuarios con UNIQUE(hilo_id, usuario_id).

**Rationale**: Separar participantes del modelo de mensaje permite: (a) múltiples participantes sin duplicar mensajes, (b) verificación eficiente de autorización (¿este usuario pertenece al hilo?) con una single-row lookup.

**Alternativa descartada**: campo `destinatario_id` directo en `HiloMensaje` (solo permitiría 2 participantes, sin posibilidad de grupos futuros).

### D4: `leido_at` por mensaje (no por hilo)

**Decision**: El marcado de lectura es individual por `MensajeInterno` (campo `leido_at: datetime | null`). El endpoint `PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer` setea `leido_at = now()` para el mensaje indicado. No hay tracking de "hilo leído" como agregado.

**Rationale**: Granularidad correcta — el usuario puede leer solo algunos mensajes del hilo. Consultar mensajes no leídos de un hilo es un filtro simple `WHERE leido_at IS NULL`.

**Trade-off**: Para saber si un hilo tiene mensajes no leídos hay que consultar `mensajes_internos`. Aceptable para el volumen esperado.

### D5: Autorización por participación, sin permiso específico

**Decision**: No se declara un permiso `inbox:usar` vía `require_permission`. En su lugar, todos los endpoints verifican que el usuario autenticado es participante del hilo (para operaciones sobre un hilo específico). Cualquier usuario activo puede crear hilos y ver su inbox.

**Rationale**: F11.2 y F3.4 de la KB indican que cualquier usuario autenticado tiene acceso a bandeja y perfil. Agregar un permiso granular sin base en el modelo de roles actual sería over-engineering.

**Guarda de seguridad**: la identidad siempre viene del JWT; el `tenant_id` del payload acota todos los queries.

## Risks / Trade-offs

- **[Riesgo] Inbox creciente sin paginación cursor-based** → Mitigación: offset/limit con límite máximo (50/página) para el MVP; cursor-based se puede agregar como mejora sin cambios de contrato.
- **[Riesgo] `leido_at` no distingue entre "leído por quién"** — es un campo en el mensaje, no en la relación usuario-mensaje → Mitigación: aceptado para el scope actual (mensajes en hilo ya tienen un participante acotado). Si se necesita tracking individual por participante, se agrega `LecturaMensaje(mensaje_id, usuario_id, leido_at)` en un change posterior.
- **[Trade-off] Sin WebSocket**: el inbox es pull-only; el usuario debe refrescar. Aceptado para MVP; notificaciones push son un change posterior.

## Migration Plan

1. Crear migración Alembic con las tres tablas nuevas (`hilos_mensaje`, `mensajes_internos`, `participantes_hilo`).
2. No hay datos a migrar (tablas nuevas).
3. Rollback: `downgrade()` hace DROP de las tres tablas en orden inverso de FK.
4. Sin downtime esperado: solo DDL aditivo.

## Open Questions

- **Mensajes del sistema**: ¿el sistema puede crear hilos automáticos (ej. notificaciones de coordinación)? Por ahora, solo usuarios crean hilos. Si se requiere, se puede agregar `origen: enum(Usuario|Sistema)` en `HiloMensaje`.
- **Cierre de hilos**: el flag `cerrado` en `HiloMensaje` existe pero el endpoint para cerrar un hilo no está en scope de C-20. Se puede agregar en un change futuro.
