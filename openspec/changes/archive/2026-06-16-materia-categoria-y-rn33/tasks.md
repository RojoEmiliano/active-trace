# Tasks: materia-categoria-y-rn33

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~120 backend |
| Suggested split | Single PR (4 commits atómicos) |

---

## Phase 1: Modelo y migración

- [ ] 1.1 Leer `backend/app/models/materia.py` y `backend/alembic/versions/` para confirmar el nombre del último archivo de migración y el número de revisión disponible
- [ ] 1.2 Agregar campo `categoria: Mapped[str | None]` con `mapped_column(String(50), nullable=True, comment="...")` en `backend/app/models/materia.py`, después del campo `estado`
- [ ] 1.3 Crear `backend/alembic/versions/20260615_0001_020_materia_categoria.py` con `upgrade()` que ejecuta `op.add_column("materia", sa.Column("categoria", sa.String(50), nullable=True))` y `downgrade()` que ejecuta `op.drop_column("materia", "categoria")`
- [ ] 1.4 Ejecutar `alembic upgrade head` en una DB de test para verificar que la migración aplica sin errores
- [ ] 1.5 Ejecutar `alembic downgrade -1` y luego `alembic upgrade head` para verificar reversibilidad

## Phase 2: Schemas Pydantic

- [ ] 2.1 Leer `backend/app/schemas/materia.py` completo antes de editar
- [ ] 2.2 Agregar `categoria: str | None = Field(default=None, max_length=50, description="Categoría para cálculo de plus salarial (RN-33)")` en `MateriaCreate`
- [ ] 2.3 Agregar `categoria: str | None = Field(default=None, max_length=50)` en `MateriaUpdate`
- [ ] 2.4 Agregar `categoria: str | None` en `MateriaRead`
- [ ] 2.5 Verificar que todos los schemas mantienen `extra='forbid'`

## Phase 3: Router (verificación)

- [ ] 3.1 Leer `backend/app/api/v1/routers/admin/materias.py` para confirmar que los endpoints POST y PATCH pasan `data.model_dump()` al service sin excluir campos — si excluyen explícitamente campos, agregar `categoria`
- [ ] 3.2 Ejecutar el test de router existente `backend/tests/test_materias_router.py` para verificar que el baseline sigue verde con los schemas actualizados

## Phase 4: Service de liquidación (TDD)

- [ ] 4.1 Leer `backend/tests/test_liquidacion_service.py` (o los archivos de test relacionados con liquidaciones) — capturar baseline de tests pasando
- [ ] 4.2 **RED**: escribir test `test_calcular_periodo_calcula_plus_por_categoria` que crea: docente con asignación en materia categoría "A" y otra en materia categoría "B", plus definido para grupo "A" y grupo "B"; verifica que el `monto_plus` refleja el cálculo por categoría y no el total de comisiones planas
- [ ] 4.3 **RED**: escribir test `test_calcular_periodo_materia_sin_categoria_usa_fallback` que crea una materia con `categoria=None` y verifica que no se lanza excepción (fallback a "sin_categoria")
- [ ] 4.4 Ejecutar los tests nuevos — confirmar que fallan (RED)
- [ ] 4.5 Extender `_get_asignaciones_vigentes()` en `backend/app/services/liquidacion_service.py` para hacer `outerjoin(Materia, ...)` y devolver `(Asignacion, rol_nombre, facturador, categoria)`
- [ ] 4.6 Actualizar el loop de `calcular_periodo()` para agrupar `n_comisiones` por categoría y calcular `monto_plus` por grupo
- [ ] 4.7 **GREEN**: ejecutar los tests nuevos — confirmar que pasan
- [ ] 4.8 **TRIANGULATE**: agregar un tercer caso con un docente que tiene 3 materias: 2 de categoría "A" y 1 de "B"; verificar que el plus de "A" se multiplica por 2 y el de "B" por 1
- [ ] 4.9 Actualizar el docstring de `calcular_periodo()` eliminando la nota de limitación del proxy
- [ ] 4.10 **REFACTOR**: extraer la lógica de agrupación por categoría a un método privado `_agrupar_por_categoria(asignaciones)` si el método `calcular_periodo()` supera 60 líneas

## Verification

- [ ] V1 `alembic upgrade head` aplica sin errores desde migración anterior
- [ ] V2 `pytest backend/tests/test_materias_router.py -v` — todos verdes
- [ ] V3 `pytest backend/tests/test_liquidacion_service.py -v` — todos verdes incluyendo los 3 nuevos casos
- [ ] V4 `pytest backend/ --cov=app --cov-report=term-missing -q` — cobertura ≥80% líneas, ≥90% reglas de negocio
- [ ] V5 `curl` o Swagger UI: `GET /api/v1/admin/materias/{id}` devuelve `"categoria": null` para materias sin categoría
- [ ] V6 `PATCH /api/v1/admin/materias/{id}` con `{"categoria": "Grado"}` devuelve `"categoria": "Grado"` en el response
