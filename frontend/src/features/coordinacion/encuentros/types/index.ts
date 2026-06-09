import { z } from "zod";

export const estadoInstanciaSchema = z.enum([
  "programado",
  "realizado",
  "cancelado",
]);

export const instanciaEncuentroAdminSchema = z.object({
  id: z.string(),
  tenant_id: z.string(),
  slot_id: z.string(),
  fecha_hora: z.string(),
  estado: estadoInstanciaSchema,
  meet_url: z.string().nullable(),
  video_url: z.string().nullable(),
  comentario: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
});

export type EstadoInstancia = z.infer<typeof estadoInstanciaSchema>;
export type InstanciaEncuentroAdmin = z.infer<typeof instanciaEncuentroAdminSchema>;
