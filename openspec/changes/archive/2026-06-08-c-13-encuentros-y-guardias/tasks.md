## 1. Modelos y Migración

- [x] 1.1 Crear `app/encuentros/models.py` con modelos SQLAlchemy 2.0 async: `SlotEncuentro` e `InstanciaEncuentro` con todos los campos de E9/E10, `tenant_id`, `deleted_at` para soft delete, FKs a `asignacion`, `materia`
- [x] 1.2 Crear `app/guardias/models.py` con modelo `Guardia` con todos los campos de E11, `tenant_id`, `deleted_at`, FKs a `asignacion`, `materia`, `carrera`, `cohorte`
- [x] 1.3 Generar migración Alembic: `alembic revision --autogenerate -m "slot_encuentro_instancia_encuentro_guardia"` y revisar el archivo generado (índices, FKs, defaults correctos)
- [x] 1.4 Verificar que la migración hace `upgrade` y `downgrade` sin errores en entorno local

## 2. Schemas Pydantic (Encuentros)

- [x] 2.1 Crear `app/encuentros/schemas.py` con `SlotEncuentroCreate` (validar `cant_semanas ∈ [0, 52]`, `fecha_unica` requerida si `cant_semanas=0`), `SlotEncuentroResponse`, `InstanciaEncuentroUpdate` (campos editables: estado, meet_url, video_url, comentario), `InstanciaEncuentroResponse`; todos con `model_config = ConfigDict(extra='forbid')`
- [x] 2.2 Agregar validador cruzado en `SlotEncuentroCreate`: si `cant_semanas=0` entonces `fecha_unica` no puede ser `None`; si `cant_semanas>0` entonces `fecha_unica` debe ser `None`
- [x] 2.3 Agregar validador en `InstanciaEncuentroUpdate`: `video_url` solo puede estar presente si `estado=Realizado`

## 3. Schemas Pydantic (Guardias)

- [x] 3.1 Crear `app/guardias/schemas.py` con `GuardiaCreate`, `GuardiaResponse`, `GuardiaListParams` (filtros opcionales: estado, materia_id, carrera_id, cohorte_id, asignacion_id, creada_desde, creada_hasta); todos con `extra='forbid'`

## 4. Repositories

- [x] 4.1 Crear `app/encuentros/repository.py` con métodos async: `create_slot`, `create_instancias_bulk`, `get_slots_by_asignacion`, `get_instancias_by_slot`, `get_instancia_by_id`, `update_instancia`, `get_all_instancias_admin` (filtros por tenant, materia, estado, rango fecha); todos filtran por `tenant_id` y `deleted_at IS NULL`
- [x] 4.2 Crear `app/guardias/repository.py` con métodos async: `create_guardia`, `get_guardias` (filtros opcionales + scope por asignacion_id para TUTOR, o todo tenant para COORDINADOR/ADMIN), `get_guardias_export`; todos filtran por `tenant_id` y `deleted_at IS NULL`

## 5. Services

- [x] 5.1 Crear `app/encuentros/service.py` con lógica de negocio: `crear_slot_recurrente` (crea SlotEncuentro + genera N instancias semanales en la misma transacción), `crear_slot_unico` (crea slot + 1 instancia), `editar_instancia` (valida regla de video_url), `generar_html` (construye fragmento HTML con instancias no canceladas ordenadas por fecha), `listar_slots`, `listar_instancias_slot`, `listar_admin`
- [x] 5.2 Crear `app/guardias/service.py` con: `registrar_guardia` (asocia a asignacion_id del usuario autenticado), `listar_guardias` (scope según permiso del usuario), `exportar_csv` (genera CSV con stdlib csv)

## 6. Routers

- [x] 6.1 Crear `app/encuentros/router.py` con endpoints: `POST /api/encuentros/slots` (`encuentros:gestionar`), `GET /api/encuentros/slots` (`encuentros:gestionar`), `GET /api/encuentros/slots/{slot_id}/instancias` (`encuentros:gestionar`), `PUT /api/encuentros/instancias/{id}` (`encuentros:gestionar`), `GET /api/encuentros/html` (`encuentros:gestionar`), `GET /api/encuentros/admin` (`encuentros:ver`)
- [x] 6.2 Crear `app/guardias/router.py` con endpoints: `POST /api/guardias` (`guardias:registrar`), `GET /api/guardias` (scope dinámico: TUTOR ve propio / COORDINADOR-ADMIN ven todo), `GET /api/guardias/export` (`guardias:ver`)
- [x] 6.3 Registrar ambos routers en el `app/main.py` (o el módulo de inclusión de routers del proyecto)

## 7. Permisos RBAC

- [x] 7.1 Agregar permisos al catálogo RBAC del proyecto: `encuentros:gestionar` para PROFESOR y COORDINADOR, `encuentros:ver` para COORDINADOR y ADMIN, `guardias:registrar` para TUTOR, `guardias:ver` para COORDINADOR y ADMIN

## 8. Tests — Encuentros

- [x] 8.1 Crear `tests/encuentros/test_service.py`: test de generación de N instancias con fechas correctas (RN-13), test de encuentro único (1 instancia), test de validación video_url solo con estado Realizado, test de cant_semanas fuera de rango
- [x] 8.2 Crear `tests/encuentros/test_router.py` (integración con DB): test POST slot recurrente crea slot + instancias correctas, test POST slot con cant_semanas=0 sin fecha_unica → 422, test PUT instancia → actualiza campos, test PUT instancia de otro tenant → 404, test GET html devuelve content-type text/html, test GET admin con COORDINADOR, test GET admin con PROFESOR → 403
- [ ] 8.3 Verificar cobertura ≥80% líneas y ≥90% reglas de negocio del módulo encuentros

## 9. Tests — Guardias

- [x] 9.1 Crear `tests/guardias/test_service.py`: test de registro de guardia asocia asignacion_id correcto, test de listado con scope de TUTOR vs COORDINADOR, test de exportación CSV contiene encabezados y datos correctos
- [x] 9.2 Crear `tests/guardias/test_router.py` (integración con DB): test POST guardia por TUTOR → 201, test POST guardia por PROFESOR → 403, test GET guardias TUTOR ve solo las propias, test GET guardias COORDINADOR ve todo el tenant, test GET guardias/export → CSV descargable, test GET guardias/export por TUTOR → 403
- [ ] 9.3 Verificar cobertura ≥80% líneas y ≥90% reglas de negocio del módulo guardias

## 10. Auditoría

- [x] 10.1 Agregar registro de auditoría en el service de encuentros: `ENCUENTRO_SLOT_CREAR` al crear slot, `ENCUENTRO_INSTANCIA_EDITAR` al editar instancia
- [x] 10.2 Agregar registro de auditoría en el service de guardias: `GUARDIA_REGISTRAR` al registrar guardia
