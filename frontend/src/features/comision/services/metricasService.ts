/**
 * features/comision/services/metricasService.ts
 *
 * GET /api/v1/monitores/seguimiento?materia_id=&cohorte_id=
 */
import { apiClient } from "@/shared/services/api";
import type { MonitorEntry } from "../types";

export async function fetchMonitorSeguimiento(
  materiaId: string,
  cohorteId?: string
): Promise<MonitorEntry[]> {
  const params: Record<string, string> = { materia_id: materiaId };
  if (cohorteId) params.cohorte_id = cohorteId;
  const { data } = await apiClient.get<MonitorEntry[]>("/api/v1/monitores/seguimiento", {
    params,
  });
  return data;
}
