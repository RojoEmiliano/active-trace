## Context

C-11 expone los alumnos atrasados pero no hay mecanismo para notificarlos. C-12 agrega la cola de emails salientes con preview, aprobación y despacho asíncrono. El sistema ya tiene AES-256 para PII, RBAC con `require_permission`, audit log, y un worker async pattern en `workers/` (aún vacío). La capa de envío efectivo (SMTP/N8N) está definida en arquitectura como módulo independiente.

## Goals / Non-Goals

**Goals:**
- Modelo `Comunicacion` con máquina de estados RN-15 y destinatario cifrado.
- Preview por alumno antes de encolar (RN-16).
- Cola masiva agrupada por `lote_id` con aprobación (RN-17).
- Worker asíncrono que procesa `Enviando` → `Enviado` / `Fallido`.
- Panel de seguimiento de estados por lote/materia.

**Non-Goals:**
- No implementa mensajería interna entre docentes (F3.4 — es C-20).
- No implementa templates complejos (editor visual, HTML rico) — el cuerpo es texto con variables simples.
- No implementa reintentos con backoff exponencial (se deja para un change futuro de observabilidad).
- No integra un message broker externo (Redis, RabbitMQ) — el volumen académico no lo justifica.

## Decisions

### D1 — Worker de polling sobre PostgreSQL (no message broker)
El worker es una tarea async periódica (`asyncio` + `AsyncSession`) que hace `SELECT ... FOR UPDATE SKIP LOCKED` sobre `Comunicacion WHERE estado = 'Enviando'`. Sin Redis ni RabbitMQ.

**Alternativa descartada**: broker externo. Agrega infraestructura sin valor real — el tenant típico envía < 200 emails por lote, y el worker puede procesar en segundos. PostgreSQL como cola es suficiente y elimina una dependencia operativa.

### D2 — Máquina de estados en el Service, no en el Worker
Las transiciones de estado (`Pendiente → Enviando`, `Enviando → Enviado/Fallido`, `Pendiente → Cancelado`) se validan en `ComunicacionService`. El Worker llama al Service, no toca el estado directamente.

**Razón**: centralizar las reglas RN-15 en un solo lugar; el Worker es solo el trigger. Facilita testing de cada transición en aislamiento.

### D3 — Preview lazy (generado al vuelo, no almacenado)
El endpoint `POST /preview` recibe `plantilla + lista de alumno_ids` y devuelve la lista de previsualizaciones renderizadas. No se persiste el preview; se persiste solo si el PROFESOR confirma el envío.

**Razón**: almacenar previews intermedios complica la limpieza de estado. El renderizado es O(N) con N = destinatarios, tolerable para el volumen esperado.

### D4 — Aprobación: lote completo O individual
`PUT /lotes/{lote_id}/aprobar` aprueba todos los `Pendiente` del lote en una transacción. `PUT /comunicaciones/{id}/aprobar` y `PUT /comunicaciones/{id}/cancelar` operan sobre mensajes individuales. Ambos requieren `comunicacion:aprobar`.

**Razón**: FL-04 Parte B describe ambas granularidades. La aprobación en bloque es la ruta habitual; la individual permite corrección de outliers.

### D5 — Cifrado en modelo (mismo patrón que PII existente)
`destinatario` usa el mismo descriptor AES-256 del `CryptoField` ya implementado en C-07 para CBU/DNI. El valor en base de datos es ciphertext; la desencriptación ocurre en el modelo al cargar el objeto.

**Razón**: consistencia con el patrón establecido; no requiere nueva infraestructura de cifrado.

### D6 — Despacho efectivo vía abstracción `IEmailSender`
El Service llama a `IEmailSender.send(destinatario, asunto, cuerpo)`. La implementación por defecto usa N8N (webhook HTTP) tal como define la arquitectura. Se puede swappear a SMTP directo por configuración de tenant.

**Razón**: aislar el cambio de proveedor de envío del dominio; facilita el testing (mock de `IEmailSender` en tests de integración del worker).

### D7 — Semilla de permisos en migración Alembic
Los permisos `comunicacion:enviar` y `comunicacion:aprobar` se insertan en la migración `0NN_comunicacion.py` junto con la tabla, siguiendo el patrón de C-04. No requiere migración separada.

## Risks / Trade-offs

- **[Risk] SELECT FOR UPDATE en alta concurrencia** → `SKIP LOCKED` garantiza que dos replicas del worker no tomen el mismo mensaje; aceptable en producción con 1-2 replicas.
- **[Risk] Worker caído deja mensajes en `Enviando` indefinidamente** → Mitigation: job de limpieza que reintenta mensajes `Enviando` con `updated_at` > 10 min (máx 3 intentos, luego → `Fallido`).
- **[Trade-off] No reintentos exponenciales** → aceptado para el MVP; mensajes fallidos son visibles en el panel y el aprobador puede re-disparar el lote.
- **[Risk] Destinatario cifrado no indexable** → se busca siempre por `lote_id` + `materia_id` + `estado`, no por destinatario directo. Índice compuesto `(tenant_id, lote_id, estado)` cubre los queries del worker y del panel.

## Migration Plan

1. Migración `0NN_comunicacion.py`:
   - Crea ENUM `comunicacion_estado`.
   - Crea tabla `comunicaciones` con índice `(tenant_id, lote_id, estado)`.
   - Inserta permisos semilla `comunicacion:enviar` y `comunicacion:aprobar`.
2. Registrar el worker en `main.py` como background task (arranca con la app en dev; en prod se puede extraer a proceso separado).
3. No hay rollback de datos — si la migración falla, `alembic downgrade -1` basta.

## Open Questions

- OQ-1: ¿N8N o SMTP directo para el MVP? Se puede configurar por env var; el switch es transparente para el dominio. Definir en infra config.
- OQ-2: ¿Límite de reintentos configurable por tenant o fijo en 3? Para el MVP: fijo en 3 en constante `MAX_RETRIES = 3`.
