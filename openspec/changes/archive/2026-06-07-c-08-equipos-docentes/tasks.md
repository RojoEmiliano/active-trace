## 1. Schemas Pydantic

- [x] 1.1 Crear `backend/app/schemas/equipo.py` con `EquipoAsignacionMasivaInput` (usuario_ids 1–50, rol_id, contexto opcional, desde, hasta, responsable_id); `ConfigDict(extra='forbid')`
- [x] 1.2 Agregar `EquipoClonarInput` (materia/carrera/cohorte origen + destino, desde_nuevo, hasta_nuevo opcional)
- [x] 1.3 Agregar `EquipoVigenciaInput` (materia_id, carrera_id, cohorte_id, desde opcional, hasta opcional)
- [x] 1.4 Agregar `EquipoVigenciaResponse` con `{"actualizadas": int}`

## 2. Servicio EquipoService — operaciones de lectura

- [x] 2.1 Crear `backend/app/services/equipo_service.py` con clase `EquipoService(session, tenant_id)`
- [x] 2.2 Implementar `mis_asignaciones(usuario_id, filtros)`: llama `AsignacionRepository.list_by_usuario` y aplica filtros de vigencia/materia/rol; retorna `list[Asignacion]`
- [x] 2.3 Implementar `listar(filtros)`: llama `AsignacionRepository.list_by_filtro` con rol_id, materia_id, cohorte_id, carrera_id, vigentes_only; retorna `list[Asignacion]`

## 3. Servicio EquipoService — asignación masiva

- [x] 3.1 Implementar `asignar_masiva(body, actor_id)`: valida que todos los `usuario_ids` existan en el tenant (una query `WHERE id IN (...)`) → 404 si alguno falta
- [x] 3.2 Construir N objetos `Asignacion` (un bucle sobre `usuario_ids`) y persistir con `session.add_all`
- [x] 3.3 Registrar audit `EQUIPO_ASIGNACION_MASIVA` con `{"usuario_ids": [...str], "rol_id": ..., "count": N}`
- [x] 3.4 Retornar `list[Asignacion]` creadas

## 4. Servicio EquipoService — clonar equipo

- [x] 4.1 Implementar `clonar(body, actor_id)`: lee asignaciones vigentes de la tripleta origen (`list_by_filtro` con `materia_id`, `carrera_id`, `cohorte_id`, `vigentes_only=True`)
- [x] 4.2 Validar que `cohorte_id_destino`, `carrera_id_destino`, `materia_id_destino` existen en el tenant → 404 si alguno falta
- [x] 4.3 Construir N objetos `Asignacion` nuevos copiando `usuario_id`, `rol_id`, `comisiones`, `responsable_id`; asignar contexto destino y nuevas fechas
- [x] 4.4 Persistir con `session.add_all` + registrar audit `EQUIPO_CLONAR` con `{"origen": {...}, "destino": {...}, "count": N}`
- [x] 4.5 Retornar `list[Asignacion]` clonadas (lista vacía si origen no tenía vigentes)

## 5. Servicio EquipoService — vigencia en bloque

- [x] 5.1 Implementar `modificar_vigencia(body, actor_id)`: ejecuta `session.execute(update(Asignacion).where(tenant+tripleta+deleted_at.is_None).values(desde=..., hasta=...))`; solo actualiza los campos no None del body
- [x] 5.2 Capturar `rowcount` del resultado y registrar audit `EQUIPO_VIGENCIA_MODIFICAR` con `{"actualizadas": rowcount, "materia_id": ..., "cohorte_id": ...}`
- [x] 5.3 Retornar `{"actualizadas": rowcount}`

## 6. Servicio EquipoService — exportar a CSV

- [x] 6.1 Implementar `exportar_csv(filtros)`: query de asignaciones con JOIN a Usuario, Rol, Materia, Carrera, Cohorte para obtener los nombres; aplicar filtros de la request
- [x] 6.2 Construir un generador Python que yield la línea de cabecera CSV y luego una fila por asignación (sin acumular en RAM)
- [x] 6.3 Retornar el generador (el router lo envuelve en `StreamingResponse`)

## 7. Router `/api/v1/equipos`

- [x] 7.1 Crear `backend/app/api/v1/routers/equipos.py` con `APIRouter(prefix="/api/v1/equipos", tags=["equipos"])`
- [x] 7.2 `GET /mis-asignaciones` — solo `get_current_user` (sin permiso extra); llama `service.mis_asignaciones`; retorna `list[AsignacionRead]`
- [x] 7.3 `GET /` — `require_permission("equipos:asignar")`; llama `service.listar`; retorna `list[AsignacionRead]`
- [x] 7.4 `POST /masiva` — `require_permission("equipos:asignar")`; llama `service.asignar_masiva`; retorna `list[AsignacionRead]` 201
- [x] 7.5 `POST /clonar` — `require_permission("equipos:asignar")`; llama `service.clonar`; retorna `list[AsignacionRead]` 201 (o 200 si lista vacía)
- [x] 7.6 `PATCH /vigencia` — `require_permission("equipos:asignar")`; llama `service.modificar_vigencia`; retorna `EquipoVigenciaResponse` 200
- [x] 7.7 `GET /exportar` — `require_permission("equipos:asignar")`; llama `service.exportar_csv`; retorna `StreamingResponse` con Content-Type `text/csv`
- [x] 7.8 Registrar router en `backend/app/main.py` (`_register_routers`)

## 8. Actualizar AsignacionRepository (si hace falta)

- [x] 8.1 Verificar que `list_by_filtro` acepta `carrera_id` y `cohorte_id` como filtros adicionales; si no, agregarlos
- [x] 8.2 Si `list_by_filtro` no soporta `WHERE id IN (usuario_ids)`, agregar método `list_by_usuario_ids(ids)` para validación de masiva

## 9. Tests — Strict TDD

- [x] 9.1 Crear `tests/test_equipo_service_masiva.py`: safety net (suite pasa antes de tocar); RED: test `masiva` crea N asignaciones; GREEN: implementar; TRIANGULATE: test rollback si usuario inexistente (≥2 casos)
- [x] 9.2 Crear `tests/test_equipo_service_clonar.py`: RED: test clonar copia asignaciones vigentes con nuevas fechas; GREEN; TRIANGULATE: origen vacío → lista vacía; solo vigentes se clonan (no vencidas)
- [x] 9.3 Crear `tests/test_equipo_service_vigencia.py`: RED: test vigencia actualiza N filas; GREEN; TRIANGULATE: tripleta sin asignaciones → 0 actualizadas
- [x] 9.4 Crear `tests/test_equipo_service_lectura.py`: mis_asignaciones filtra por usuario; listar filtra por cohorte; export_csv genera líneas correctas
- [x] 9.5 Crear `tests/test_equipos_router.py`: E2E para los 6 endpoints; 201/200/403/404/422; aislamiento multi-tenant en masiva y clonar

## 10. Verificación final

- [x] 10.1 Suite completa `pytest backend/ -x --tb=short`; todos los tests existentes siguen pasando (425 passed, 2 skipped)
- [x] 10.2 Coverage ≥80% líneas con `pytest --cov=app` (92% total, equipo_service 89%)
