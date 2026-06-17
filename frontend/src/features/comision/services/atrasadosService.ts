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
  cohorteId: string
): Promise<AlumnoAtrasado[]> {
  const { data } = await apiClient.get<unknown>("/api/v1/analisis/atrasados", {
    params: { materia_id: materiaId, cohorte_id: cohorteId },
  });

  return atrasadosResponseSchema.parse(data);
}
