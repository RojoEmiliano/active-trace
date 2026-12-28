import { z } from "zod";

export const estadoTareaSchema = z.enum([
  "Pendiente",
  "En progreso",
  "Resuelta",
  "Cancelada",
]);

export const tareaResponseSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  titulo: z.string(),
  descripcion: z.string().nullable(),
  asignado_a: z.string(),
  asignado_por: z.string(),
  estado: estadoTareaSchema,
  materia_id: z.string().nullable(),
  contexto_id: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  deleted_at: z.string().nullable(),
});

export const comentarioResponseSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  tarea_id: z.string(),
  autor_id: z.string(),
  texto: z.string(),
  creado_at: z.string(),
});

export const tareaListResponseSchema = z.object({
  items: z.array(tareaResponseSchema),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
});

export const comentarioListResponseSchema = z.object({
  items: z.array(comentarioResponseSchema),
  total: z.number(),
});

export const tareaFormSchema = z.object({
  titulo: z.string().min(1, "El título es requerido"),
  descripcion: z.string().optional(),
  asignado_a: z.string().min(1, "El docente asignado es requerido"),
  materia_id: z.string().optional(),
});

export type EstadoTarea = z.infer<typeof estadoTareaSchema>;

/** Los cambios de estado que acepta la API (TRANSICIONES_VALIDAS en tarea_service.py). */
export const SIGUIENTES: Record<EstadoTarea, EstadoTarea[]> = {
  Pendiente: ["En progreso", "Cancelada"],
  "En progreso": ["Resuelta", "Cancelada", "Pendiente"],
  Resuelta: [],
  Cancelada: [],
};
export type TareaResponse = z.infer<typeof tareaResponseSchema>;
export type ComentarioResponse = z.infer<typeof comentarioResponseSchema>;
export type TareaListResponse = z.infer<typeof tareaListResponseSchema>;
export type ComentarioListResponse = z.infer<typeof comentarioListResponseSchema>;
export type TareaForm = z.infer<typeof tareaFormSchema>;

export interface TareaCreateRequest {
  titulo: string;
  descripcion?: string;
  asignado_a: string;
  materia_id?: string;
}
