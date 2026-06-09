import { z } from "zod";

export const convocatoriaOutSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  materia_id: z.string(),
  cohorte_id: z.string(),
  tipo: z.string(),
  instancia: z.string(),
  dias_disponibles: z.number(),
  fecha_inicio: z.string(),
  cupos_por_dia: z.number(),
  created_at: z.string(),
  cupos_libres: z.number(),
  convocados: z.number(),
  reservas_activas: z.number(),
});

export const metricasColoquiosSchema = z.object({
  total_alumnos_convocados: z.number(),
  convocatorias_activas: z.number(),
  reservas_activas: z.number(),
  notas_registradas: z.number(),
});

export const alumnosImportResultSchema = z.object({
  total_vinculados: z.number(),
});

export const convocatoriaFormSchema = z.object({
  materia_id: z.string().min(1, "La materia es requerida"),
  cohorte_id: z.string().min(1, "La cohorte es requerida"),
  instancia: z.string().min(1, "El nombre de la instancia es requerido"),
  dias_disponibles: z.number({ invalid_type_error: "Debe ser un número" }).int().min(1, "Mínimo 1 día"),
  fecha_inicio: z.string().min(1, "La fecha de inicio es requerida"),
  cupos_por_dia: z.number({ invalid_type_error: "Debe ser un número" }).int().min(1, "Mínimo 1 cupo"),
});

export type ConvocatoriaOut = z.infer<typeof convocatoriaOutSchema>;
export type MetricasColoquios = z.infer<typeof metricasColoquiosSchema>;
export type AlumnosImportResult = z.infer<typeof alumnosImportResultSchema>;
export type ConvocatoriaForm = z.infer<typeof convocatoriaFormSchema>;
