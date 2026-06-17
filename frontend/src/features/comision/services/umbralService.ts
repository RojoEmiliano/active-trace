/**
 * features/comision/services/umbralService.ts
 *
 * GET  /api/v1/umbral/?asignacion_id=<uuid>       → UmbralMateria
 * POST /api/v1/umbral/                             → UmbralMateria (crear)
 * PUT  /api/v1/umbral/{umbral_id}                 → UmbralMateria (actualizar)
 *
 * El endpoint GET devuelve id="00000000-0000-0000-0000-000000000000" cuando
 * no existe umbral configurado (defaults). En ese caso se usa POST, sino PUT.
 */
import { apiClient } from "@/shared/services/api";
import { umbralMateriaSchema, type UmbralMateria } from "../types";

const NULL_UUID = "00000000-0000-0000-0000-000000000000";

export async function fetchUmbral(asignacionId: string): Promise<UmbralMateria> {
  const { data } = await apiClient.get<unknown>("/api/v1/umbral/", {
    params: { asignacion_id: asignacionId },
  });
  return umbralMateriaSchema.parse(data);
}

export async function saveUmbral(
  current: UmbralMateria,
  materiaId: string,
  payload: { umbral_pct: number; valores_aprobatorios: string[] }
): Promise<UmbralMateria> {
  if (current.id === NULL_UUID) {
    const { data } = await apiClient.post<unknown>("/api/v1/umbral/", {
      asignacion_id: current.asignacion_id,
      materia_id: materiaId,
      ...payload,
    });
    return umbralMateriaSchema.parse(data);
  }

  const { data } = await apiClient.put<unknown>(`/api/v1/umbral/${current.id}`, payload);
  return umbralMateriaSchema.parse(data);
}
