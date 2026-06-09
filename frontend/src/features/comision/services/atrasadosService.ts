/**
 * features/comision/services/atrasadosService.ts
 *
 * GET /api/v1/analisis/atrasados?materia_id=&cohorte_id=
 */
import { apiClient } from "@/shared/services/api";
import { z } from "zod";
import { alumnoAtrasadoSchema, type AlumnoAtrasado } from "../types";

const atrasadosResponseSchema = z.array(alumnoAtrasadoSchema);

export async function fetchAtrasados(
  materiaId: string,
  cohorteId?: string
): Promise<AlumnoAtrasado[]> {
  const params: Record<string, string> = { materia_id: materiaId };
  if (cohorteId) params.cohorte_id = cohorteId;

  const { data } = await apiClient.get<unknown>("/api/v1/analisis/atrasados", {
    params,
  });

  return atrasadosResponseSchema.parse(data);
}
