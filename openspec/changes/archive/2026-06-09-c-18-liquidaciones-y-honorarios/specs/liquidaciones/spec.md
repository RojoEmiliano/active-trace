## ADDED Requirements

### Requirement: calcular-periodo

**What**: Calcula las liquidaciones de todos los docentes no-facturantes para un período (cohorte × mes).

**Endpoint**: `POST /api/v1/liquidaciones/calcular`

**Payload**:
```json
{ "cohorte_id": "uuid", "periodo": "2025-07" }
```

**Lógica (RN-34)**:
```
Para cada docente con asignaciones vigentes en el período:
  monto_base  = SalarioBase(rol, periodo).monto
  monto_plus  = Σ( SalarioPlus(grupo, rol, periodo).monto × N_comisiones_del_grupo )
  total       = monto_base + monto_plus
  es_nexo     = (rol == "nexo")
  excluido    = usuario.facturador
```

**Guard**: `liquidaciones:calcular`

**Errores**: 
- 409 si ya existe una liquidación cerrada para ese período/cohorte.
- 422 si no existe `SalarioBase` vigente para algún rol encontrado.

---

### Requirement: ver-liquidaciones

**What**: Lista las liquidaciones de un período con filtros opcionales.

**Endpoint**: `GET /api/v1/liquidaciones?cohorte_id=&periodo=&usuario_id=`

**Guard**: `liquidaciones:ver`

**Response**: lista paginada de `LiquidacionOut` con `monto_base`, `monto_plus`, `total`, `es_nexo`, `excluido_por_factura`, `estado`.

---

### Requirement: cerrar-liquidacion

**What**: Cierra todas las liquidaciones de un período/cohorte (inmutable, RN-22).

**Endpoint**: `POST /api/v1/liquidaciones/cerrar`

**Payload**: `{ "cohorte_id": "uuid", "periodo": "2025-07" }`

**Guard**: `liquidaciones:cerrar`

**Efecto**: todas las `Liquidacion` del período pasan a `estado = "cerrada"`. Genera audit `LIQUIDACION_CERRAR`.

**Error**: 409 si ya está cerrada.

---

### Requirement: historial-liquidaciones

**What**: Acceso al historial de períodos cerrados.

**Endpoint**: `GET /api/v1/liquidaciones/historial?cohorte_id=`

**Guard**: `liquidaciones:ver`

**Response**: lista de períodos únicos con estado, fecha de cierre y total consolidado.

---

### Requirement: kpis-liquidaciones

**What**: KPIs de segmentación contable (F10.6, RN-38).

**Endpoint**: `GET /api/v1/liquidaciones/kpis?cohorte_id=&periodo=`

**Guard**: `liquidaciones:ver`

**Response**:
```json
{
  "total_general": 125000.00,
  "total_nexo": 18000.00,
  "total_facturantes": 35000.00,
  "docentes_liquidados": 12,
  "docentes_facturantes": 3
}
```
