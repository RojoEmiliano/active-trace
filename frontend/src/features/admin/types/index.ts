import { z } from "zod";

// Carrera y Cohorte usan mayúscula; Materia, minúscula. Así lo define la API.
export const estadoEstructuraSchema = z.enum(["Activa", "Inactiva"]);

// ---------------------------------------------------------------------------
// Carrera
// ---------------------------------------------------------------------------
export const carreraSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  codigo: z.string(),
  nombre: z.string(),
  estado: estadoEstructuraSchema,
  created_at: z.string(),
  updated_at: z.string(),
});

export const carreraFormSchema = z.object({
  codigo: z.string().min(1, "El código es requerido"),
  nombre: z.string().min(1, "El nombre es requerido"),
  estado: estadoEstructuraSchema,
});

export type Carrera = z.infer<typeof carreraSchema>;
export type CarreraForm = z.infer<typeof carreraFormSchema>;

// ---------------------------------------------------------------------------
// Cohorte
// ---------------------------------------------------------------------------
export const cohorteSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  carrera_id: z.string(),
  nombre: z.string(),
  anio: z.number(),
  vig_desde: z.string(),
  vig_hasta: z.string().nullable(),
  estado: estadoEstructuraSchema,
  created_at: z.string(),
  updated_at: z.string(),
});

export const cohorteFormSchema = z.object({
  carrera_id: z.string().min(1, "La carrera es requerida"),
  nombre: z.string().min(1, "El nombre es requerido"),
  anio: z.number({ required_error: "El año es requerido" }).int().min(2000),
  vig_desde: z.string().min(1, "La fecha de inicio es requerida"),
  vig_hasta: z.string().optional(),
  estado: estadoEstructuraSchema,
});

export type Cohorte = z.infer<typeof cohorteSchema>;
export type CohorteForm = z.infer<typeof cohorteFormSchema>;

// ---------------------------------------------------------------------------
// Materia
// ---------------------------------------------------------------------------
export const materiaSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  codigo: z.string(),
  nombre: z.string(),
  estado: z.enum(["activa", "inactiva"]),
  created_at: z.string(),
  updated_at: z.string(),
});

export const materiaFormSchema = z.object({
  codigo: z.string().min(1, "El código es requerido"),
  nombre: z.string().min(1, "El nombre es requerido"),
  estado: z.enum(["activa", "inactiva"]),
});

export type Materia = z.infer<typeof materiaSchema>;
export type MateriaForm = z.infer<typeof materiaFormSchema>;

// ---------------------------------------------------------------------------
// Usuario (vista admin)
// ---------------------------------------------------------------------------
export const usuarioAdminSchema = z.object({
  id: z.string(),
  email: z.string(),
  nombre: z.string().nullable(),
  apellidos: z.string().nullable(),
  estado: z.enum(["activo", "inactivo"]),
  facturador: z.boolean(),
  created_at: z.string(),
});

export type UsuarioAdmin = z.infer<typeof usuarioAdminSchema>;

// ---------------------------------------------------------------------------
// Auditoría
// ---------------------------------------------------------------------------
export const auditLogSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  actor_id: z.string(),
  impersonado_id: z.string().nullable(),
  materia_id: z.string().nullable(),
  accion: z.string(),
  detalle: z.record(z.unknown()).nullable(),
  filas_afectadas: z.number(),
  ip: z.string().nullable(),
  user_agent: z.string().nullable(),
  fecha_hora: z.string(),
});

export type AuditLog = z.infer<typeof auditLogSchema>;

export interface AuditFiltros {
  fecha_desde?: string;
  fecha_hasta?: string;
  accion?: string;
  usuario_id?: string;
}
