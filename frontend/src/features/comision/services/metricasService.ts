/**
 * features/comision/services/metricasService.ts
 *
 * GET /api/v1/metricas/docente?materia_id=
 */
import { apiClient } from "@/shared/services/api";
import { metricasDocenteSchema, type MetricasDocente } from "../types";

export async function fetchMetricasDocente(
  materiaId: string
): Promise<MetricasDocente> {
  const { data } = await apiClient.get<unknown>("/api/v1/metricas/docente", {
    params: { materia_id: materiaId },
  });
  return metricasDocenteSchema.parse(data);
}
