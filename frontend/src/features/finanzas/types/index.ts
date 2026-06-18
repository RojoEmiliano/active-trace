import { z } from "zod";

// ---------------------------------------------------------------------------
// SalarioBase
// ---------------------------------------------------------------------------
export const salarioBaseSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  rol: z.string(),
  monto: z.number(),
  desde: z.string(),
  hasta: z.string().nullable(),
  created_at: z.string(),
});

export const salarioBaseFormSchema = z.object({
  rol: z.enum(["PROFESOR", "TUTOR", "NEXO", "COORDINADOR"]),
  monto: z.number({ required_error: "El monto es requerido" }).positive("El monto debe ser positivo"),
  desde: z.string().min(1, "La fecha de inicio es requerida"),
  hasta: z.string().optional(),
});

export type SalarioBase = z.infer<typeof salarioBaseSchema>;
export type SalarioBaseForm = z.infer<typeof salarioBaseFormSchema>;

// ---------------------------------------------------------------------------
// SalarioPlus
// ---------------------------------------------------------------------------
export const salarioPlusSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  grupo: z.string(),
  rol: z.string(),
  descripcion: z.string().nullable(),
  monto: z.number(),
  desde: z.string(),
  hasta: z.string().nullable(),
  created_at: z.string(),
});

export const salarioPlusFormSchema = z.object({
  grupo: z.string().min(1, "El grupo es requerido"),
  rol: z.enum(["PROFESOR", "TUTOR", "NEXO", "COORDINADOR"]),
  descripcion: z.string().optional(),
  monto: z.number({ required_error: "El monto es requerido" }).positive("El monto debe ser positivo"),
  desde: z.string().min(1, "La fecha de inicio es requerida"),
  hasta: z.string().optional(),
});

export type SalarioPlus = z.infer<typeof salarioPlusSchema>;
export type SalarioPlusForm = z.infer<typeof salarioPlusFormSchema>;

// ---------------------------------------------------------------------------
// Liquidacion
// ---------------------------------------------------------------------------
export const liquidacionSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  usuario_id: z.string(),
  usuario_nombre: z.string(),
  usuario_apellidos: z.string(),
  cohorte_id: z.string(),
  periodo: z.string(),
  rol: z.string(),
  monto_base: z.number(),
  monto_plus: z.number(),
  total: z.number(),
  es_nexo: z.boolean(),
  excluido_por_factura: z.boolean(),
  estado: z.enum(["abierta", "cerrada"]),
  created_at: z.string(),
  updated_at: z.string(),
});

export const calcularPeriodoSchema = z.object({
  cohorte_id: z.string().min(1, "La cohorte es requerida"),
  periodo: z.string().regex(/^\d{4}-\d{2}$/, "Formato AAAA-MM"),
});

export const cerrarPeriodoSchema = z.object({
  cohorte_id: z.string().min(1, "La cohorte es requerida"),
  periodo: z.string().regex(/^\d{4}-\d{2}$/, "Formato AAAA-MM"),
});

export type Liquidacion = z.infer<typeof liquidacionSchema>;
export type CalcularPeriodoRequest = z.infer<typeof calcularPeriodoSchema>;
export type CerrarPeriodoRequest = z.infer<typeof cerrarPeriodoSchema>;

// ---------------------------------------------------------------------------
// KPIs
// ---------------------------------------------------------------------------
export const kpisLiquidacionSchema = z.object({
  total_general: z.number(),
  total_nexo: z.number(),
  total_facturantes: z.number(),
  docentes_liquidados: z.number(),
  docentes_facturantes: z.number(),
});

export type KpisLiquidacion = z.infer<typeof kpisLiquidacionSchema>;

// ---------------------------------------------------------------------------
// Historial
// ---------------------------------------------------------------------------
export const historialPeriodoSchema = z.object({
  cohorte_id: z.string(),
  periodo: z.string(),
  estado: z.enum(["abierta", "cerrada"]),
  total_consolidado: z.number(),
  cerrada_at: z.string().nullable(),
});

export type HistorialPeriodo = z.infer<typeof historialPeriodoSchema>;

// ---------------------------------------------------------------------------
// Factura
// ---------------------------------------------------------------------------
export const facturaSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  usuario_id: z.string(),
  usuario_nombre: z.string(),
  usuario_apellidos: z.string(),
  periodo: z.string(),
  detalle: z.string(),
  referencia_archivo: z.string().nullable(),
  tamano_kb: z.number().nullable(),
  monto: z.number().nullable(),
  estado: z.enum(["pendiente", "abonada"]),
  abonada_at: z.string().nullable(),
  created_at: z.string(),
});

export const facturaFormSchema = z.object({
  usuario_id: z.string().min(1, "El usuario es requerido"),
  periodo: z.string().regex(/^\d{4}-\d{2}$/, "Formato AAAA-MM"),
  detalle: z.string().min(1, "El detalle es requerido"),
  monto: z.preprocess(
    (val) => (typeof val === "number" && isNaN(val) ? undefined : val),
    z.number().positive("El monto debe ser mayor a 0").optional()
  ),
});

export type Factura = z.infer<typeof facturaSchema>;
export type FacturaForm = z.infer<typeof facturaFormSchema>;
