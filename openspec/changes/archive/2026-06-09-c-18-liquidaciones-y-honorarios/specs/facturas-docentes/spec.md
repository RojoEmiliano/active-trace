## ADDED Requirements

### Requirement: facturas-crud

**What**: ABM de comprobantes de docentes que facturan sus honorarios.

**Endpoints**:
- `GET /api/v1/facturas?usuario_id=&estado=&periodo=` → lista paginada
- `POST /api/v1/facturas` → carga nueva factura (FINANZAS o el propio docente facturante)
- `PATCH /api/v1/facturas/{id}/estado` → cambia estado a `abonada` (FINANZAS)
- `DELETE /api/v1/facturas/{id}` → soft delete (solo si `estado == "pendiente"`)

**Payload crear**:
```json
{
  "usuario_id": "uuid",
  "periodo": "2025-07",
  "detalle": "Honorarios docentes julio 2025",
  "referencia_archivo": "facturas/2025-07/doc123.pdf",
  "tamano_kb": 245.0
}
```

**Guard**: `facturas:gestionar` (FINANZAS); un docente con `facturas:ver` puede ver sus propias facturas.

**Validaciones**:
- Solo docentes con `usuario.facturador = true` pueden tener facturas.
- No se puede cargar dos facturas del mismo `(usuario_id, periodo)` activas.
- Estado solo avanza `pendiente → abonada` (sin retroceso).
