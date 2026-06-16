/**
 * features/comision/types/index.ts — TypeScript types and Zod schemas for the
 * comision module. All API response types are inferred from Zod schemas.
 */
import { z } from "zod";

// ---------------------------------------------------------------------------
// API response schemas
// ---------------------------------------------------------------------------

export const alumnoAtrasadoSchema = z.object({
  alumno_id: z.string(),
  nombre: z.string(),
  email: z.string(),
  cohorte_id: z.string().nullable(),
  entregas_faltantes: z.number().int().nonnegative(),
  calificacion_promedio: z.number().nullable(),
});

export const actividadDetectadaSchema = z.object({
  nombre: z.string(),
  tipo: z.enum(["numerica", "textual"]),
});

export const importarResponseSchema = z.object({
  actividades_detectadas: z.array(actividadDetectadaSchema),
  total_alumnos: z.number().int(),
  mensaje: z.string().optional(),
});

export const calificacionCargarResponseSchema = z.object({
  importadas: z.number().int().nonnegative(),
});

export const estadoComunicacionSchema = z.enum([
  "Pendiente",
  "Enviando",
  "Enviado",
  "Fallido",
  "Cancelado",
]);

export const comunicacionSchema = z.object({
  id: z.string(),
  materia_id: z.string(),
  destinatario_email: z.string(),
  destinatario_nombre: z.string(),
  asunto: z.string(),
  cuerpo: z.string(),
  estado: estadoComunicacionSchema,
  created_at: z.string(),
});

export const umbralMateriaSchema = z.object({
  materia_id: z.string(),
  porcentaje: z.number().min(0).max(100),
  ventana_dias: z.number().int().positive().nullable(),
});

export const ultimaCalificacionSchema = z.object({
  alumno_nombre: z.string(),
  actividad: z.string(),
  calificacion: z.number(),
  fecha: z.string(),
});

export const metricasDocenteSchema = z.object({
  total_importaciones: z.number().int().nonnegative(),
  total_comunicaciones_enviadas: z.number().int().nonnegative(),
  ultima_importacion: z.string().nullable(),
  ultimas_calificaciones: z.array(ultimaCalificacionSchema),
});

export const comunicacionEstadoResponseSchema = z.object({
  id: z.string(),
  estado: estadoComunicacionSchema,
});

// ---------------------------------------------------------------------------
// Form schemas (Zod — used with react-hook-form)
// ---------------------------------------------------------------------------

export const umbralFormSchema = z.object({
  porcentaje: z
    .number({ invalid_type_error: "Debe ser un número" })
    .min(0, "Mínimo 0%")
    .max(100, "Máximo 100%"),
  ventana_dias: z
    .number({ invalid_type_error: "Debe ser un número" })
    .int("Debe ser un número entero")
    .positive("Debe ser mayor a 0")
    .nullable(),
});

export const comunicarFormSchema = z.object({
  alumno_ids: z.array(z.string()).min(1, "Seleccioná al menos un alumno"),
  asunto: z.string().min(1, "El asunto es requerido"),
  cuerpo: z.string().min(1, "El cuerpo del mensaje es requerido"),
});

// ---------------------------------------------------------------------------
// TypeScript types (inferred from schemas)
// ---------------------------------------------------------------------------

export type AlumnoAtrasado = z.infer<typeof alumnoAtrasadoSchema>;
export type ActividadDetectada = z.infer<typeof actividadDetectadaSchema>;
export type ImportarResponse = z.infer<typeof importarResponseSchema>;
export type CalificacionCargarResponse = z.infer<typeof calificacionCargarResponseSchema>;
export type EstadoComunicacion = z.infer<typeof estadoComunicacionSchema>;
export type Comunicacion = z.infer<typeof comunicacionSchema>;
export type UmbralMateria = z.infer<typeof umbralMateriaSchema>;
export type UltimaCalificacion = z.infer<typeof ultimaCalificacionSchema>;
export type MetricasDocente = z.infer<typeof metricasDocenteSchema>;
export type UmbralForm = z.infer<typeof umbralFormSchema>;
export type ComunicarForm = z.infer<typeof comunicarFormSchema>;

// ---------------------------------------------------------------------------
// Request payload types
// ---------------------------------------------------------------------------

export interface CrearComunicacionRequest {
  materia_id: string;
  destinatarios: { alumno_id: string }[];
  asunto: string;
  cuerpo: string;
}

// ---------------------------------------------------------------------------
// Ranking y notas finales (C-38)
// ---------------------------------------------------------------------------

export interface RankingItem {
  entrada_padron_id: string;
  nombre: string;
  apellidos: string;
  actividades_aprobadas: number;
  nota_promedio: number | null;
  posicion: number;
}

export interface NotaFinal {
  entrada_padron_id: string;
  nombre: string;
  apellidos: string;
  actividades: string[];
  nota_promedio: number | null;
  aprobado_final: boolean;
}
