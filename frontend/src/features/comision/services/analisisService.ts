/**
 * features/comision/services/analisisService.ts
 *
 * API calls for ranking and notas-finales endpoints.
 *
 * Endpoints (backend):
 *   GET /api/v1/analisis/ranking?materia_id=&cohorte_id=
 *   GET /api/v1/analisis/notas-finales?materia_id=&cohorte_id=
 *   GET /api/v1/analisis/notas-finales?materia_id=&cohorte_id=&formato=csv
 */
import { apiClient } from "@/shared/services/api";
import type { RankingItem, NotaFinal } from "../types";

const BASE = "/api/v1/analisis";

export async function getRanking(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<RankingItem[]> {
  const { data } = await apiClient.get<RankingItem[]>(`${BASE}/ranking`, {
    params: { cohorte_id: params.cohorteId, materia_id: params.materiaId },
  });
  return data;
}

export async function getNotasFinales(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<NotaFinal[]> {
  const { data } = await apiClient.get<NotaFinal[]>(`${BASE}/notas-finales`, {
    params: { cohorte_id: params.cohorteId, materia_id: params.materiaId },
  });
  return data;
}

export async function getNotasFinalesCSV(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(`${BASE}/notas-finales`, {
    params: {
      cohorte_id: params.cohorteId,
      materia_id: params.materiaId,
      formato: "csv",
    },
    responseType: "blob",
  });
  return data;
}
