# Proposal: materia-categoria-y-rn33

**Change**: `materia-categoria-y-rn33`
**Type**: feat
**Governance**: MEDIO
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

La regla de negocio RN-33 define que el plus salarial varía según la categoría de la materia que dicta el docente. Hoy el modelo `Materia` (en `backend/app/models/materia.py`) no tiene campo `categoria`, lo que obliga a `LiquidacionService.calcular_periodo()` a usar el total de comisiones del docente en la cohorte como proxy para calcular el plus. Este comportamiento está documentado en el docstring de `calcular_periodo()`: "Como el modelo actual de Materia no expone campo 'grupo', N_comisiones es el total de comisiones del docente en la cohorte para el período."

El resultado práctico es que un docente con dos materias de categorías distintas recibe el mismo plus que si tuviera dos materias de la misma categoría, lo cual viola RN-33. El sistema de liquidaciones produce valores incorrectos en cualquier tenant donde los docentes tengan asignaciones mixtas.

Este change agrega el campo `categoria` al modelo `Materia`, introduce la migración de schema correspondiente, actualiza los schemas Pydantic y el router de materias para exponer el campo, y refina `calcular_periodo()` para utilizar la categoría real de cada materia en el cálculo de plus, reemplazando la aproximación actual.

**Success looks like**:
- `GET /api/v1/admin/materias/{id}` incluye el campo `categoria` en el response.
- `POST /api/v1/admin/materias` y `PATCH /api/v1/admin/materias/{id}` aceptan `categoria`.
- `calcular_periodo()` agrupa el plus por `categoria` de la materia, no por total de comisiones planas.
- Tests de `LiquidacionService` cubren el escenario: docente con materias de categorías A y B obtiene plus correcto para cada grupo.
- La migración Alembic aplica sin errores en una DB limpia y en upgrade desde estado anterior.
- `NULL` en `categoria` (campo opcional) es válido y el servicio lo maneja con fallback documentado.

---

## 2. Scope

### Commit 1: `feat(materias): agregar campo categoria al modelo y migración`
- `backend/app/models/materia.py` — agregar `categoria: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="Categoría de la materia para cálculo de plus salarial (RN-33)")`.
- `backend/alembic/versions/<timestamp>_020_materia_categoria.py` — nueva migración: `ALTER TABLE materia ADD COLUMN categoria VARCHAR(50)`. Downgrade: `DROP COLUMN categoria`.

### Commit 2: `feat(materias): exponer categoria en schemas y router`
- `backend/app/schemas/materia.py` — agregar `categoria: str | None = Field(default=None, max_length=50)` en `MateriaCreate`, `MateriaUpdate` y `MateriaRead`.
- `backend/app/api/v1/routers/admin/materias.py` — el campo se incluye automáticamente via schemas; verificar que el router de create/update delega correctamente al servicio.

### Commit 3: `feat(liquidaciones): calcular plus por categoria de materia (RN-33)`
- `backend/app/services/liquidacion_service.py` — actualizar `calcular_periodo()`:
  - Cargar la materia de cada asignación para obtener su `categoria`.
  - Calcular N_comisiones por grupo de `categoria` en lugar del total global.
  - Si `categoria` es `None`, tratar como grupo `"sin_categoria"` (fallback explícito).
  - Actualizar el docstring eliminando la nota de limitación.

### Commit 4: `test(liquidaciones): cubrir calculo por categoria (RN-33)`
- `backend/tests/test_liquidacion_service.py` (o `test_liquidacion_router.py`) — agregar casos:
  - Docente con 2 asignaciones de materias con `categoria="A"` → plus × 2 para grupo A.
  - Docente con 1 asignación categoría A y 1 categoría B → plus correcto para cada grupo.
  - Materia sin categoría → fallback a "sin_categoria", no lanza excepción.

---

## 3. Out of Scope

- Definir un catálogo cerrado de categorías válidas (enum de DB) — la decisión de usar free-text o enum se pospone; este change usa `VARCHAR(50)` nullable sin constraint CHECK.
- UI para gestionar categorías de materia — fuera del scope de este change.
- Modificar la grilla salarial (`SalarioPlus`) para añadir el campo `categoria` — la grilla ya tiene `grupo`; el mapeo `materia.categoria → plus.grupo` es parte de la lógica del service.
- Recalcular retroactivamente liquidaciones ya cerradas.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| Migración rompe producción si la tabla `materia` tiene volumen alto | La columna es nullable con default NULL — el ALTER TABLE es no-bloqueante en PostgreSQL moderno para columnas nullable sin default de función |
| `calcular_periodo()` carga lazily relaciones de Materia en un loop (N+1) | Resolver con una query que traiga materias junto con las asignaciones en un solo JOIN; verificar con `EXPLAIN` en tests |
| Plus incorrecto si `materia.categoria` no coincide con `salario_plus.grupo` | Documentar claramente en el docstring que el tenant debe alinear los valores; no hay validación automática en este change |
| Tests existentes de liquidación asumen el comportamiento del proxy y podrían fallar | Leer `backend/tests/test_liquidacion_service.py` antes de implementar y actualizar los tests afectados |
