import { z } from "zod";

export const asignacionReadSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  usuario_id: z.string().nullable(),
  usuario_nombre: z.string().nullable(),
  usuario_apellidos: z.string().nullable(),
  rol_id: z.string().nullable(),
  rol_nombre: z.string().nullable(),
  desde: z.string(),
  hasta: z.string().nullable(),
  materia_id: z.string().nullable(),
  materia_nombre: z.string().nullable(),
  carrera_id: z.string().nullable(),
  cohorte_id: z.string().nullable(),
  comisiones: z.array(z.string()),
  responsable_id: z.string().nullable(),
  estado_vigencia: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const equipoVigenciaResponseSchema = z.object({
  actualizadas: z.number(),
});

export const asignacionMasivaFormSchema = z.object({
  usuario_ids: z.array(z.string()).min(1, "Seleccioná al menos un docente"),
  rol_id: z.string().min(1, "El rol es requerido"),
  materia_id: z.string().optional(),
  carrera_id: z.string().optional(),
  cohorte_id: z.string().optional(),
  desde: z.string().min(1, "La fecha de inicio es requerida"),
  hasta: z.string().optional(),
});

export const clonarEquipoFormSchema = z.object({
  materia_id_origen: z.string().min(1, "La materia origen es requerida"),
  carrera_id_origen: z.string().min(1, "La carrera origen es requerida"),
  cohorte_id_origen: z.string().min(1, "La cohorte origen es requerida"),
  materia_id_destino: z.string().min(1, "La materia destino es requerida"),
  carrera_id_destino: z.string().min(1, "La carrera destino es requerida"),
  cohorte_id_destino: z.string().min(1, "La cohorte destino es requerida"),
  desde_nuevo: z.string().min(1, "La fecha de inicio es requerida"),
  hasta_nuevo: z.string().optional(),
});

export type AsignacionRead = z.infer<typeof asignacionReadSchema>;
export type EquipoVigenciaResponse = z.infer<typeof equipoVigenciaResponseSchema>;
export type AsignacionMasivaForm = z.infer<typeof asignacionMasivaFormSchema>;
export type ClonarEquipoForm = z.infer<typeof clonarEquipoFormSchema>;

export interface AsignacionMasivaRequest {
  usuario_ids: string[];
  rol_id: string;
  materia_id?: string;
  carrera_id?: string;
  cohorte_id?: string;
  comisiones?: string[];
  desde: string;
  hasta?: string;
}

export interface ClonarEquipoRequest {
  materia_id_origen: string;
  carrera_id_origen: string;
  cohorte_id_origen: string;
  materia_id_destino: string;
  carrera_id_destino: string;
  cohorte_id_destino: string;
  desde_nuevo: string;
  hasta_nuevo?: string;
}

export interface VigenciaUpdateRequest {
  materia_id: string;
  carrera_id: string;
  cohorte_id: string;
  desde?: string;
  hasta?: string;
}
