import { apiClient } from "@/shared/services/api";
import type {
  AsignacionRead,
  AsignacionMasivaRequest,
  ClonarEquipoRequest,
  VigenciaUpdateRequest,
  EquipoVigenciaResponse,
} from "../types";

const BASE = "/api/v1/equipos";

export async function getMisAsignaciones(): Promise<AsignacionRead[]> {
  const { data } = await apiClient.get<AsignacionRead[]>(`${BASE}/mis-asignaciones`);
  return data;
}

export async function getAsignaciones(): Promise<AsignacionRead[]> {
  const { data } = await apiClient.get<AsignacionRead[]>(`${BASE}/`);
  return data;
}

export async function postMasiva(payload: AsignacionMasivaRequest): Promise<AsignacionRead[]> {
  const { data } = await apiClient.post<AsignacionRead[]>(`${BASE}/masiva`, payload);
  return data;
}

export async function postClonar(payload: ClonarEquipoRequest): Promise<AsignacionRead[]> {
  const { data } = await apiClient.post<AsignacionRead[]>(`${BASE}/clonar`, payload);
  return data;
}

export async function patchVigencia(payload: VigenciaUpdateRequest): Promise<EquipoVigenciaResponse> {
  const { data } = await apiClient.patch<EquipoVigenciaResponse>(`${BASE}/vigencia`, payload);
  return data;
}

export function getExportarUrl(): string {
  return `${apiClient.defaults.baseURL ?? ""}${BASE}/exportar`;
}
