## 1. Modelo y Migración

- [x] 1.1 Crear `backend/app/models/aviso.py`: modelo `Aviso` con ENUMs `AvisoAlcance` (Global/PorMateria/PorCohorte/PorRol) y `AvisoSeveridad` (Info/Advertencia/Crítico), campos `materia_id` (nullable), `cohorte_id` (nullable), `rol_destino` (nullable), `titulo`, `cuerpo`, `inicio_en`, `fin_en` (nullable), `orden int`, `activo bool`, `requiere_ack bool`, TenantMixin, SoftDeleteMixin
- [x] 1.2 Crear modelo `AcknowledgmentAviso` en el mismo archivo: `aviso_id FK`, `usuario_id FK`, `confirmado_at datetime`, unique constraint `(aviso_id, usuario_id)`
- [x] 1.3 Crear migración Alembic `010_avisos_acknowledgment.py`: ENUMs `aviso_alcance` y `aviso_severidad`, tabla `aviso` con índice `(tenant_id, activo, inicio_en, fin_en)`, tabla `acknowledgment_aviso` con unique constraint e índice `(aviso_id, usuario_id)`, semilla de permiso `avisos:publicar` para roles COORDINADOR y ADMIN
- [x] 1.4 Importar `Aviso` y `AcknowledgmentAviso` en `backend/app/models/__init__.py`

## 2. Schemas Pydantic

- [x] 2.1 Crear `backend/app/schemas/aviso.py`: `AvisoCreateSchema` y `AvisoUpdateSchema` con `model_config = ConfigDict(extra='forbid')`, todos los campos de E13; validador que exige `materia_id` si `alcance=PorMateria` y `cohorte_id` si `alcance=PorCohorte`
- [x] 2.2 Agregar `AvisoResponseSchema`: todos los campos del modelo más `id` y `tenant_id`
- [x] 2.3 Agregar `AckResponseSchema`: `aviso_id`, `usuario_id`, `confirmado_at`
- [x] 2.4 Agregar `AvisoContadoresSchema`: `total_confirmados int`, `total_destinatarios_estimados int`

## 3. Repository

- [x] 3.1 Crear `backend/app/repositories/aviso_repo.py`: `AvisoRepository` con `create(tenant_id, data: AvisoCreateSchema) → Aviso`, `update(tenant_id, aviso_id, data: AvisoUpdateSchema) → Aviso`, `soft_delete(tenant_id, aviso_id) → None`
- [x] 3.2 Agregar al repo: `get_by_id(tenant_id, aviso_id) → Aviso | None`, `get_feed(tenant_id, roles_activos: list[str], cohorte_ids: list[UUID], materia_ids: list[UUID], usuario_id: UUID, ahora: datetime) → list[Aviso]` — aplica todos los filtros de RN-18/19/20 y excluye acks ya confirmados (LEFT JOIN sobre `acknowledgment_aviso`)
- [x] 3.3 Agregar al repo: `count_confirmados(aviso_id) → int` y `count_destinatarios(tenant_id, aviso: Aviso) → int` (estimación según scope)
- [x] 3.4 Crear `AcknowledgmentRepository` en el mismo archivo: `create_or_ignore(aviso_id, usuario_id) → AcknowledgmentAviso` — upsert idempotente usando `ON CONFLICT DO NOTHING`

## 4. Service

- [x] 4.1 Crear `backend/app/services/aviso_service.py`: `AvisoService` con `crear_aviso(tenant_id, actor_id, data: AvisoCreateSchema) → AvisoResponseSchema` — llama a repo, audita `AVISO_PUBLICAR`
- [x] 4.2 Agregar: `editar_aviso(tenant_id, actor_id, aviso_id, data: AvisoUpdateSchema) → AvisoResponseSchema` — verifica existencia en tenant, actualiza, audita `AVISO_EDITAR`
- [x] 4.3 Agregar: `eliminar_aviso(tenant_id, actor_id, aviso_id) → None` — soft delete, audita `AVISO_ELIMINAR`
- [x] 4.4 Agregar: `get_feed(tenant_id, actor_id, roles_activos, cohorte_ids, materia_ids) → list[AvisoResponseSchema]` — extrae contexto del usuario (roles/cohortes/materias vigentes) y delega al repo
- [x] 4.5 Agregar: `confirmar_ack(tenant_id, actor_id, aviso_id) → AckResponseSchema` — verifica que el aviso exista en el tenant y tenga `requiere_ack=true`; llama a `AcknowledgmentRepository.create_or_ignore`; audita `AVISO_ACK`
- [x] 4.6 Agregar: `get_contadores(tenant_id, actor_id, aviso_id) → AvisoContadoresSchema` — verifica permiso `avisos:publicar`, retorna contadores derivados del repo

## 5. Router

- [x] 5.1 Crear `backend/app/api/v1/routers/avisos.py`: `POST /` (require `avisos:publicar`), `GET /` feed del usuario autenticado (sin permiso especial; filtros extraídos del JWT)
- [x] 5.2 Agregar al router: `PUT /{aviso_id}` (require `avisos:publicar`), `DELETE /{aviso_id}` (require `avisos:publicar`), `POST /{aviso_id}/ack` (cualquier usuario autenticado), `GET /{aviso_id}/acks` (require `avisos:publicar`)
- [x] 5.3 Registrar router en `backend/app/main.py` con prefix `/api/v1/avisos`

## 6. Tests Unitarios de Service (Strict TDD)

- [x] 6.1 RED→GREEN: `test_crear_aviso_global_exitoso` — aviso con `alcance=Global` se crea y retorna id
- [x] 6.2 RED→GREEN+TRIANGULATE: `test_crear_aviso_por_materia_sin_materia_id_falla` y `test_crear_aviso_por_cohorte_sin_cohorte_id_falla` — validación de campos obligatorios por alcance
- [x] 6.3 RED→GREEN: `test_feed_excluye_fuera_de_vigencia` — aviso con `fin_en` pasado no aparece en feed
- [x] 6.4 RED→GREEN+TRIANGULATE: `test_feed_alcance_por_rol_solo_para_rol_destino` y `test_feed_alcance_global_para_todos` — filtrado por scope
- [x] 6.5 RED→GREEN: `test_feed_excluye_aviso_ya_confirmado` — aviso con `requiere_ack=true` y ack existente no aparece en feed
- [x] 6.6 RED→GREEN: `test_feed_sin_ack_requerido_siempre_visible` — aviso `requiere_ack=false` aparece aunque exista ack
- [x] 6.7 RED→GREEN+TRIANGULATE: `test_ack_crea_registro` y `test_ack_idempotente_no_duplica` — segunda llamada retorna 200 sin nuevo registro
- [x] 6.8 RED→GREEN: `test_ack_en_aviso_sin_requiere_ack_falla_422` — intento de ack en aviso sin flag
- [x] 6.9 RED→GREEN: `test_contadores_derivados` — `total_confirmados` = COUNT real de `AcknowledgmentAviso`; no campo desnormalizado

## 7. Tests de Integración con Router (real DB)

- [x] 7.1 RED→GREEN: `test_crear_aviso_403_sin_permiso` y `test_crear_aviso_201_con_permiso` — RBAC en POST /
- [x] 7.2 RED→GREEN: `test_feed_solo_avisos_vigentes` — GET / retorna solo avisos dentro de la ventana de vigencia
- [x] 7.3 RED→GREEN: `test_tenant_isolation_feed` — aviso de tenant A no aparece en feed de usuario de tenant B
- [x] 7.4 RED→GREEN: `test_ack_200_idempotente` — POST /{id}/ack dos veces retorna 200 ambas; un solo registro en BD
- [x] 7.5 RED→GREEN: `test_ack_404_aviso_otro_tenant` — ack en aviso de otro tenant retorna 404
- [x] 7.6 RED→GREEN: `test_soft_delete_aviso_no_aparece_en_feed` — DELETE /{id} y luego GET / no incluye el aviso
- [x] 7.7 RED→GREEN: `test_contadores_403_sin_permiso` y `test_contadores_200_con_valores_correctos` — GET /{id}/acks

## 8. Tests de Auditoría

- [x] 8.1 RED→GREEN: `test_audit_aviso_publicar_generado` — `AVISO_PUBLICAR` en audit log tras crear aviso
- [x] 8.2 RED→GREEN: `test_audit_aviso_ack_generado` — `AVISO_ACK` en audit log tras confirmar lectura
