## 1. Modelos ORM y migración Alembic

- [x] 1.1 Crear `backend/app/models/evaluacion.py` con los modelos `Evaluacion`, `EvaluacionAlumno`, `ReservaEvaluacion` y `ResultadoEvaluacion`, todos con mixins `(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin)`. Incluir enums `EvaluacionTipo` (Parcial, TP, Coloquio, Recuperatorio) y `ReservaEstado` (Activa, Cancelada). Verificar restricciones UNIQUE para `EvaluacionAlumno(evaluacion_id, alumno_id)` y `ResultadoEvaluacion(evaluacion_id, alumno_id)`.
- [x] 1.2 Crear migración Alembic `backend/alembic/versions/009_coloquios.py` con `upgrade()` que crea las tablas `evaluacion`, `evaluacion_alumno`, `reserva_evaluacion`, `resultado_evaluacion` con FKs hacia `materia`, `cohorte`, `usuario` (tablas existentes). Incluir `downgrade()` con `drop_table` en orden inverso respetando FKs.
- [x] 1.3 Registrar los modelos nuevos en `backend/alembic/env.py` (o donde se importan los modelos para Alembic autogenerate) para que la migración los detecte.
- [ ] 1.4 Verificar que `alembic upgrade head` aplica la migración sin errores sobre la DB de test.

## 2. Permisos RBAC

- [x] 2.1 Agregar los permisos `coloquios:gestionar` y `coloquios:reservar` al seed de permisos existente (o como data migration en `009_coloquios.py`). Asignar `coloquios:gestionar` a roles COORDINADOR y ADMIN; `coloquios:reservar` al rol ALUMNO.

## 3. Repositorios

- [x] 3.1 Crear `backend/app/repositories/evaluacion_repo.py` con `EvaluacionRepository(BaseRepository[Evaluacion])`. Agregar método `get_for_update(id)` usando `select(...).with_for_update()` para la operación atómica de reserva, y método `get_metricas(tenant_id)` que retorna contadores agregados (convocatorias activas, total alumnos convocados, reservas activas, notas registradas) en una sola query SQL.
- [x] 3.2 Crear `backend/app/repositories/reserva_repo.py` con `ReservaRepository(BaseRepository[ReservaEvaluacion])`. Agregar: `get_activa_por_alumno_evaluacion(alumno_id, evaluacion_id)` (para detectar duplicados), `count_activas(evaluacion_id)` (para cálculo de cupos), y `get_agenda(evaluacion_id)` con join a `usuario` para datos de nombre/apellidos.
- [x] 3.3 Crear `backend/app/repositories/resultado_repo.py` con `ResultadoRepository(BaseRepository[ResultadoEvaluacion])`. Agregar `get_por_evaluacion(evaluacion_id)` con join a `usuario` para nombre/apellidos.
- [x] 3.4 Crear `backend/app/repositories/evaluacion_alumno_repo.py` con `EvaluacionAlumnoRepository` para gestionar la tabla asociativa. Métodos: `importar(evaluacion_id, alumno_ids)` (upsert masivo), `alumno_habilitado(evaluacion_id, alumno_id)` (booleano), `count_convocados(evaluacion_id)`.

## 4. Schemas Pydantic

- [x] 4.1 Crear `backend/app/schemas/coloquio.py` con todos los DTOs del módulo usando `model_config = ConfigDict(extra='forbid')`. Incluir: `ConvocatoriaCreate`, `ConvocatoriaUpdate`, `ConvocatoriaOut` (con `cupos_libres`, `convocados`, `reservas_activas`), `AlumnosImportPayload`, `AlumnosImportResult`, `ReservaOut`, `ResultadoCreate`, `ResultadoUpdate`, `ResultadoOut`, `MetricasColoquiosOut`.

## 5. Servicio de negocio

- [x] 5.1 Crear `backend/app/services/coloquio_service.py` con `ColoquioService`. Implementar método `crear_convocatoria(data, materia_id, cohorte_id, actor)` que valida existencia de materia/cohorte en el tenant y crea la `Evaluacion`. Registrar auditoría `COLOQUIO_CREAR`.
- [x] 5.2 Implementar `importar_alumnos(evaluacion_id, alumno_ids, actor)` en `ColoquioService`: valida que todos los `alumno_id` pertenezcan al tenant, ejecuta upsert via `EvaluacionAlumnoRepository.importar()`. Registrar auditoría `COLOQUIO_ALUMNO_IMPORTAR`.
- [x] 5.3 Implementar `reservar_turno(evaluacion_id, alumno_id, actor)` en `ColoquioService`: (a) verificar habilitación del alumno, (b) `get_for_update` sobre `Evaluacion` para lock, (c) calcular cupos libres, (d) si cupos == 0 → lanzar error 409, (e) verificar no-duplicado activo, (f) crear `ReservaEvaluacion`. Todo en una sola transacción. Registrar auditoría `COLOQUIO_RESERVA_CREAR`.
- [x] 5.4 Implementar `cancelar_reserva(reserva_id, alumno_id)` en `ColoquioService`: verificar que la reserva pertenece al alumno, cambiar `estado=Cancelada` (no hard delete).
- [x] 5.5 Implementar `registrar_resultado(evaluacion_id, alumno_id, nota_final, actor)` y `modificar_resultado(resultado_id, nota_final, actor)` en `ColoquioService`. Verificar restricción de unicidad (un resultado por par). Registrar auditoría correspondiente.
- [x] 5.6 Implementar `cerrar_convocatoria(evaluacion_id, actor)` en `ColoquioService`: soft delete de `Evaluacion` y cancelación masiva de todas las `ReservaEvaluacion` activas asociadas, en una sola transacción.

## 6. Routers API

- [x] 6.1 Crear `backend/app/api/v1/routers/coloquios/__init__.py` y `convocatorias.py`. Implementar: `POST /api/coloquios/convocatorias` (crear), `GET /api/coloquios/convocatorias` (listar con métricas), `PATCH /api/coloquios/convocatorias/{id}` (editar), `DELETE /api/coloquios/convocatorias/{id}` (cerrar). Todos requieren `coloquios:gestionar`.
- [x] 6.2 Agregar al router de convocatorias: `POST /api/coloquios/convocatorias/{id}/alumnos` (importar alumnos habilitados) y `GET /api/coloquios/metricas` (panel de métricas). Requieren `coloquios:gestionar`.
- [x] 6.3 Crear `backend/app/api/v1/routers/coloquios/reservas.py`. Implementar: `POST /api/coloquios/convocatorias/{id}/reservas` (reservar turno, requiere `coloquios:reservar`), `DELETE /api/coloquios/reservas/{reserva_id}` (cancelar propia, requiere `coloquios:reservar`), `GET /api/coloquios/mis-reservas` (ver propias, requiere `coloquios:reservar`), `GET /api/coloquios/reservas` (agenda para COORDINADOR/ADMIN, requiere `coloquios:gestionar`).
- [x] 6.4 Crear `backend/app/api/v1/routers/coloquios/resultados.py`. Implementar: `POST /api/coloquios/convocatorias/{id}/resultados` (registrar), `GET /api/coloquios/convocatorias/{id}/resultados` (consultar), `PATCH /api/coloquios/resultados/{resultado_id}` (modificar). Todos requieren `coloquios:gestionar`.
- [x] 6.5 Registrar el router `coloquios` en el router principal `backend/app/api/v1/__init__.py` o donde se montan los routers existentes.

## 7. Tests — Modelos y migración

- [x] 7.1 Crear `backend/tests/test_evaluacion_model.py`: test de construcción de `Evaluacion`, `ReservaEvaluacion`, `ResultadoEvaluacion`; verificar que `tenant_id` es obligatorio, que `deleted_at` default es `None` y que los enums de tipo y estado son válidos.
- [x] 7.2 Crear `backend/tests/test_evaluacion_repo.py`: test de CRUD básico y de aislamiento multi-tenant para `EvaluacionRepository`; test de `get_for_update` retorna el objeto con lock dentro de transacción; test de `get_metricas` con datos conocidos.

## 8. Tests — Reglas de negocio críticas

- [x] 8.1 Crear `backend/tests/test_coloquio_service.py` — Sección cupos: test (a) creación de turno con cupo disponible crea reserva; (b) reserva cuando cupo = 0 lanza error 409; (c) dos reservas sobre el mismo turno con cupo = 1 → exactamente una exitosa (simular concurrencia con dos llamadas secuenciales a `reservar_turno` dentro de la misma transacción o usando task concurrency).
- [x] 8.2 Continuar `test_coloquio_service.py` — Sección habilitación: test que alumno no habilitado es rechazado con 403; test que alumno habilitado en otra convocatoria no puede reservar en esta.
- [x] 8.3 Continuar `test_coloquio_service.py` — Sección métricas: test que `get_metricas` retorna `convocados`, `reservas_activas`, `cupos_libres` correctos después de importar alumnos, reservar y cancelar una reserva.
- [x] 8.4 Crear `backend/tests/test_coloquio_service.py` — Sección resultados: test de registro exitoso; test de rechazo por resultado duplicado (409); test de modificación de nota existente.
- [x] 8.5 Crear `backend/tests/test_coloquio_service.py` — Sección cierre: test que al cerrar convocatoria se cancela automáticamente todas las reservas activas; test que la convocatoria queda soft-deleted.

## 9. Tests — Endpoints E2E

- [x] 9.1 Crear `backend/tests/test_coloquios_e2e.py`: test E2E de creación de convocatoria (`POST /api/coloquios/convocatorias`) con COORDINADOR autenticado → 201; test con ALUMNO → 403.
- [x] 9.2 Agregar a `test_coloquios_e2e.py`: test de importación de alumnos habilitados → 200 con total correcto; test con `usuario_id` inválido → 422.
- [x] 9.3 Agregar a `test_coloquios_e2e.py`: test de reserva con ALUMNO habilitado y cupo disponible → 201; test sin cupo → 409; test ALUMNO no habilitado → 403; test reserva duplicada → 409.
- [x] 9.4 Agregar a `test_coloquios_e2e.py`: test de cancelación de reserva propia → 204; test de cancelación de reserva ajena → 403.
- [x] 9.5 Agregar a `test_coloquios_e2e.py`: test de registro de resultado → 201; test de resultado duplicado → 409; test de modificación → 200; test de listado de resultados → 200 con datos correctos.
- [x] 9.6 Agregar a `test_coloquios_e2e.py`: test de métricas globales → 200 con contadores coherentes; test de cierre de convocatoria → 204 y reservas canceladas.

## 10. Verificación final

- [ ] 10.1 Ejecutar `pytest backend/tests/ -x --tb=short` y confirmar que toda la suite pasa (no solo los tests nuevos).
- [ ] 10.2 Verificar cobertura con `pytest --cov=app/models/evaluacion --cov=app/repositories/evaluacion_repo --cov=app/repositories/reserva_repo --cov=app/services/coloquio_service --cov-report=term-missing` — ≥80% líneas en cada módulo nuevo.
- [ ] 10.3 Confirmar que los logs de auditoría (`COLOQUIO_CREAR`, `COLOQUIO_ALUMNO_IMPORTAR`, `COLOQUIO_RESERVA_CREAR`, `COLOQUIO_RESULTADO_REGISTRAR`) se generan correctamente en los tests E2E.
