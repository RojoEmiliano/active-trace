## 1. Modelos de mensajería

- [x] 1.1 Crear `backend/app/models/mensajeria.py` con los modelos `HiloMensaje`, `MensajeInterno` y `ParticipanteHilo` (con mixins `UUIDPrimaryKeyMixin`, `TenantMixin`, `TimestampMixin`, `SoftDeleteMixin`)
- [x] 1.2 Agregar los modelos nuevos al `__init__` de `backend/app/models/` para que Alembic los detecte

## 2. Migración Alembic

- [x] 2.1 Identificar el `down_revision` correcto leyendo el último archivo en `backend/alembic/versions/`
- [x] 2.2 Crear `backend/alembic/versions/<rev>_add_mensajeria_interna.py` con `upgrade()` que crea las tres tablas y `downgrade()` que las elimina

## 3. Schemas Pydantic — Perfil

- [x] 3.1 Crear `backend/app/schemas/perfil.py` con `PerfilResponse` (todos los campos visibles) y `PerfilUpdateRequest` (solo campos editables, `extra='forbid'`, campos de solo lectura ausentes)

## 4. Schemas Pydantic — Inbox

- [x] 4.1 Crear `backend/app/schemas/inbox.py` con `HiloResponse`, `HiloCreateRequest`, `MensajeResponse`, `MensajeCreateRequest`; todos con `extra='forbid'`

## 5. Repository — Inbox

- [x] 5.1 Crear `backend/app/repositories/inbox_repository.py` con métodos: `get_hilos_por_usuario(tenant_id, user_id)`, `get_hilo_si_participante(tenant_id, hilo_id, user_id)`, `crear_hilo(tenant_id, creador_id, asunto, cuerpo, destinatarios)`, `agregar_mensaje(tenant_id, hilo_id, autor_id, cuerpo)`, `marcar_leido(tenant_id, hilo_id, mensaje_id, user_id)`

## 6. Service — Perfil

- [x] 6.1 Crear `backend/app/services/perfil_service.py` con `get_perfil(db, tenant_id, user_id) -> Usuario` y `update_perfil(db, tenant_id, user_id, datos: PerfilUpdateRequest) -> Usuario`

## 7. Service — Inbox

- [x] 7.1 Crear `backend/app/services/inbox_service.py` con `listar_hilos(db, tenant_id, user_id)`, `crear_hilo(db, tenant_id, user_id, datos)`, `responder_hilo(db, tenant_id, hilo_id, user_id, datos)`, `marcar_leido(db, tenant_id, hilo_id, mensaje_id, user_id)`

## 8. Routers

- [x] 8.1 Crear `backend/app/api/v1/routers/perfil.py` con `GET /api/v1/perfil` y `PATCH /api/v1/perfil` (identidad desde `get_current_user`)
- [x] 8.2 Crear `backend/app/api/v1/routers/inbox.py` con `GET /api/v1/inbox`, `POST /api/v1/inbox`, `POST /api/v1/inbox/{hilo_id}/mensajes`, `PATCH /api/v1/inbox/{hilo_id}/mensajes/{id}/leer`
- [x] 8.3 Registrar ambos routers en `backend/app/main.py`

## 9. Tests — Perfil (TDD strict)

- [x] 9.1 Crear `tests/test_perfil.py`: RED test `GET /api/v1/perfil` retorna 200 con campos del usuario autenticado
- [x] 9.2 GREEN: implementar `GET /api/v1/perfil` mínimo para pasar el test
- [x] 9.3 TRIANGULATE: agregar test `PATCH /api/v1/perfil` con campos editables → 200
- [x] 9.4 Agregar test `PATCH /api/v1/perfil` con campo `cuil` → 422 (extra='forbid')
- [x] 9.5 Agregar test `GET /api/v1/perfil` sin auth → 401
- [x] 9.6 REFACTOR: extraer helpers de fixtures si hay duplicación

## 10. Tests — Inbox (TDD strict)

- [x] 10.1 Crear `tests/test_inbox.py`: RED test `GET /api/v1/inbox` retorna 200 con lista vacía para usuario sin hilos
- [x] 10.2 GREEN: implementar `GET /api/v1/inbox` mínimo
- [x] 10.3 TRIANGULATE: agregar test `POST /api/v1/inbox` crea hilo → 201
- [x] 10.4 Agregar test `GET /api/v1/inbox` lista el hilo creado
- [x] 10.5 Agregar test `POST /api/v1/inbox/{hilo_id}/mensajes` agrega mensaje → 201
- [x] 10.6 Agregar test `PATCH /api/v1/inbox/{hilo_id}/mensajes/{id}/leer` marca leído → 200 (idempotente)
- [x] 10.7 Agregar test no-participante intenta responder → 403
- [x] 10.8 Agregar test hilo cerrado rechaza mensajes → 422
- [x] 10.9 Agregar test tenant isolation: usuario A no ve hilos de usuario B de otro tenant
- [x] 10.10 REFACTOR: limpiar helpers y fixtures

## 11. Verificación final

- [x] 11.1 Correr `python -m pytest tests/test_perfil.py tests/test_inbox.py -v` — todos los tests en verde
- [x] 11.2 Verificar cobertura de reglas de negocio ≥ 90% en los módulos nuevos
