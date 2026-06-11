## ADDED Requirements

### Requirement: salario-base-crud

**What**: CRUD de `SalarioBase` con vigencia temporal por tenant.

**Endpoints**:
- `GET /api/v1/liquidaciones/grilla/base` → lista todos los registros del tenant
- `POST /api/v1/liquidaciones/grilla/base` → crea nuevo registro
- `PATCH /api/v1/liquidaciones/grilla/base/{id}` → actualiza monto o fechas
- `DELETE /api/v1/liquidaciones/grilla/base/{id}` → elimina (soft delete)

**Payload (crear/actualizar)**:
```json
{ "rol": "PROFESOR|TUTOR|NEXO|COORDINADOR", "monto": 12500.00, "desde": "2025-01-01", "hasta": null }
```

**Guard**: `liquidaciones:configurar-salarios` (FINANZAS)

**Validaciones**:
- No puede haber dos registros activos del mismo rol en el mismo período (unicidad de vigencia).
- `monto` > 0.

---

### Requirement: salario-plus-crud

**What**: CRUD de `SalarioPlus` con vigencia temporal por tenant.

**Endpoints**:
- `GET /api/v1/liquidaciones/grilla/plus` → lista todos
- `POST /api/v1/liquidaciones/grilla/plus` → crea
- `PATCH /api/v1/liquidaciones/grilla/plus/{id}` → actualiza
- `DELETE /api/v1/liquidaciones/grilla/plus/{id}` → soft delete

**Payload**:
```json
{ "grupo": "PROG", "rol": "PROFESOR", "descripcion": "Plus programación", "monto": 3000.00, "desde": "2025-01-01", "hasta": null }
```

**Guard**: `liquidaciones:configurar-salarios`
