/**
 * features/comision/services/umbralService.ts
 *
 * GET   /api/v1/umbral/{materia_id}
 * PATCH /api/v1/umbral/{materia_id}
 */
import { apiClient } from "@/shared/services/api";
import { umbralMateriaSchema, type UmbralMateria } from "../types";

export async function fetchUmbral(materiaId: string): Promise<UmbralMateria> {
  const { data } = await apiClient.get<unknown>(
    `/api/v1/umbral/${materiaId}`
  );
  return umbralMateriaSchema.parse(data);
}

export async function patchUmbral(
  materiaId: string,
  payload: { porcentaje: number; ventana_dias: number | null }
): Promise<UmbralMateria> {
  const { data } = await apiClient.patch<unknown>(
    `/api/v1/umbral/${materiaId}`,
    payload
  );
  return umbralMateriaSchema.parse(data);
}
