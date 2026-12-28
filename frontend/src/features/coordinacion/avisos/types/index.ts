import { z } from "zod";

export const avisoAlcanceSchema = z.enum(["Global", "PorMateria", "PorCohorte", "PorRol"]);
export const avisoSeveridadSchema = z.enum(["Info", "Advertencia", "Critico"]);

export const avisoResponseSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  titulo: z.string(),
  cuerpo: z.string(),
  alcance: avisoAlcanceSchema,
  severidad: avisoSeveridadSchema,
  materia_id: z.string().nullable(),
  cohorte_id: z.string().nullable(),
  rol_destino: z.string().nullable(),
  requiere_ack: z.boolean(),
  orden: z.number(),
  inicio_en: z.string(),
  fin_en: z.string().nullable(),
  activo: z.boolean(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const ackResponseSchema = z.object({
  aviso_id: z.string(),
  usuario_id: z.string(),
  confirmado_at: z.string(),
});

export const avisoContadoresSchema = z.object({
  total_confirmados: z.number(),
  total_destinatarios_estimados: z.number(),
});

export const avisoFormSchema = z.object({
  titulo: z.string().min(1, "El título es requerido").max(300),
  cuerpo: z.string().min(1, "El cuerpo es requerido"),
  alcance: avisoAlcanceSchema,
  severidad: avisoSeveridadSchema,
  materia_id: z.string().optional(),
  cohorte_id: z.string().optional(),
  rol_destino: z.string().optional(),
  requiere_ack: z.boolean(),
  orden: z.number().int().nonnegative(),
  inicio_en: z.string().min(1, "La fecha de inicio es requerida"),
  fin_en: z.string().optional(),
}).superRefine((aviso, ctx) => {
  const falta = (path: string, message: string) =>
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: [path], message });
  if (aviso.alcance === "PorMateria" && !aviso.materia_id) falta("materia_id", "Seleccioná la materia");
  if (aviso.alcance === "PorCohorte" && !aviso.cohorte_id) falta("cohorte_id", "Seleccioná la cohorte");
  if (aviso.alcance === "PorRol" && !aviso.rol_destino) falta("rol_destino", "Seleccioná el rol");
});

export type AvisoAlcance = z.infer<typeof avisoAlcanceSchema>;
export type AvisoSeveridad = z.infer<typeof avisoSeveridadSchema>;
export type AvisoResponse = z.infer<typeof avisoResponseSchema>;
export type AckResponse = z.infer<typeof ackResponseSchema>;
export type AvisoContadores = z.infer<typeof avisoContadoresSchema>;
export type AvisoForm = z.infer<typeof avisoFormSchema>;
