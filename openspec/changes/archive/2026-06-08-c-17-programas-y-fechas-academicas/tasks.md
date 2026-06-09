## 1. Modelos y migración

- [x] 1.1 Crear `app/models/programa_materia.py` con el modelo SQLAlchemy `ProgramaMateria` (campos: `id` UUID PK, `tenant_id`, `materia_id`, `carrera_id`, `cohorte_id`, `titulo`, `referencia_archivo`, `cargado_at`, `deleted_at` para soft delete)
- [x] 1.2 Crear `app/models/fecha_academica.py` con el modelo SQLAlchemy `FechaAcademica` (campos: `id` UUID PK, `tenant_id`, `materia_id`, `cohorte_id`, `tipo` enum Parcial|TP|Coloquio|Recuperatorio, `numero`, `periodo`, `fecha`, `titulo`, `deleted_at` para soft delete)
- [x] 1.3 Agregar índice UNIQUE condicional en `programa_materia` sobre `(tenant_id, materia_id, carrera_id, cohorte_id)` WHERE `deleted_at IS NULL`
- [x] 1.4 Agregar índice UNIQUE condicional en `fecha_academica` sobre `(tenant_id, materia_id, cohorte_id, tipo, numero)` WHERE `deleted_at IS NULL`
- [x] 1.5 Generar migración Alembic con ambas tablas e índices: `alembic revision --autogenerate -m "programa_materia_fecha_academica"` y revisar el script generado

## 2. Schemas Pydantic

- [x] 2.1 Crear `app/schemas/programas.py` con `ProgramaMateriaCreate` (materia_id, carrera_id, cohorte_id, titulo, referencia_archivo), `ProgramaMateriaResponse` (todos los campos excepto deleted_at). `extra='forbid'` en todos los schemas.
- [x] 2.2 Crear `app/schemas/fechas_academicas.py` con `FechaAcademicaCreate` (materia_id, cohorte_id, tipo, numero, periodo, fecha, titulo), `FechaAcademicaUpdate` (fecha, titulo, periodo — todos opcionales), `FechaAcademicaResponse` (todos los campos activos), `FragmentoLmsResponse` (campo `fragmento: str`). `extra='forbid'` en todos.

## 3. Repositorios

- [x] 3.1 Crear `app/repositories/programa_materia_repository.py` con métodos: `get_activo(tenant_id, materia_id, carrera_id, cohorte_id)`, `crear(tenant_id, data)` (con upsert lógico: soft delete del activo anterior si existe), `soft_delete(tenant_id, id)`, `get_by_id(tenant_id, id)`. Toda query filtra por `tenant_id`.
- [x] 3.2 Crear `app/repositories/fecha_academica_repository.py` con métodos: `crear(tenant_id, data)`, `actualizar(tenant_id, id, data)`, `soft_delete(tenant_id, id)`, `listar(tenant_id, filtros)`, `get_by_id(tenant_id, id)`. Toda query filtra por `tenant_id`.

## 4. Servicios

- [x] 4.1 Crear `app/services/programa_materia_service.py` con lógica de negocio: delegar al repositorio, validar pertenencia del materia_id/carrera_id/cohorte_id al tenant antes de crear.
- [x] 4.2 Crear `app/services/fecha_academica_service.py` con lógica de negocio: delegar al repositorio, detectar y propagar `409 Conflict` cuando ya existe la combinación única activa, implementar `generar_fragmento_lms(tenant_id, materia_id, cohorte_id)` que genera texto markdown tabulado con las fechas ordenadas por `fecha` ascendente.

## 5. Routers

- [x] 5.1 Crear `app/routers/programas.py` con los endpoints:
  - `POST /api/programas` — crear/reemplazar programa; `require_permission("estructura:gestionar")`
  - `GET /api/programas` — consultar programa activo por filtros `materia_id`, `carrera_id`, `cohorte_id`
  - `DELETE /api/programas/{id}` — soft delete; `require_permission("estructura:gestionar")`
- [x] 5.2 Crear `app/routers/fechas_academicas.py` con los endpoints:
  - `POST /api/fechas-academicas` — crear fecha; `require_permission("estructura:gestionar")`
  - `GET /api/fechas-academicas` — listar con filtros opcionales `materia_id`, `cohorte_id`, `tipo`, `periodo`
  - `PATCH /api/fechas-academicas/{id}` — editar fecha; `require_permission("estructura:gestionar")`
  - `DELETE /api/fechas-academicas/{id}` — soft delete; `require_permission("estructura:gestionar")`
  - `GET /api/fechas-academicas/fragmento-lms` — generar fragmento LMS (requiere autenticación, lectura pública para roles del tenant)
- [x] 5.3 Registrar ambos routers en el `app/main.py` (o el punto de entrada principal de la aplicación)

## 6. Tests — ProgramaMateria

- [x] 6.1 Escribir tests de repositorio: crear programa, consultar activo, soft delete, upsert lógico (reemplaza el anterior)
- [x] 6.2 Escribir tests de servicio: validación de pertenencia de entidades al tenant, propagación de errores del repositorio
- [x] 6.3 Escribir tests de endpoint (integración): `POST /api/programas` crea correctamente, devuelve 403 sin permiso, devuelve 404 si no existe
- [x] 6.4 Escribir test de aislamiento de tenant: usuario del tenant A no puede ver ni modificar programas del tenant B

## 7. Tests — FechaAcademica

- [x] 7.1 Escribir tests de repositorio: crear, listar con filtros, actualizar, soft delete, detección de duplicado
- [x] 7.2 Escribir tests de servicio: generación de fragmento LMS (con fechas, sin fechas, orden correcto por fecha)
- [x] 7.3 Escribir tests de endpoint (integración): CRUD completo, `409 Conflict` en duplicado, `GET fragmento-lms` retorna markdown válido
- [x] 7.4 Escribir test de aislamiento de tenant: usuario del tenant A no puede acceder a fechas del tenant B

## 8. Verificación final

- [ ] 8.1 Ejecutar la suite completa de tests y verificar cobertura ≥80% de líneas y ≥90% de reglas de negocio
- [ ] 8.2 Verificar que la migración Alembic corre y hace rollback limpiamente (`upgrade head` / `downgrade -1`)
- [ ] 8.3 Revisar que ningún archivo backend supera 500 LOC
