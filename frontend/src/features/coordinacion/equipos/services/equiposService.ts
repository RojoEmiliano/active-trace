import { apiClient } from "@/shared/services/api";
import { sinVacios } from "@/shared/utils/payload";
import type {
  AsignacionRead,
  AsignacionMasivaRequest,
  ClonarEquipoRequest,
  VigenciaUpdateRequest,
  EquipoVigenciaResponse,
} from "../types";

const BASE = "/api/v1/equipos";

export interface RolItem { id: string; nombre: string; }

export interface AsignacionCreatePayload {
  usuario_id?: string;
  rol_id?: string;
  desde: string;
  hasta?: string;
  cohorte_id?: string;
  materia_id?: string;
  carrera_id?: string;
}

export async function getRoles(): Promise<RolItem[]> {
  const { data } = await apiClient.get<{ id: string; nombre: string }[]>("/api/v1/rbac/roles");
  return data;
}

export async function postAsignacion(payload: AsignacionCreatePayload): Promise<AsignacionRead> {
  const { data } = await apiClient.post<AsignacionRead>("/api/v1/asignaciones/", payload);
  return data;
}

export async function getMisAsignaciones(): Promise<AsignacionRead[]> {
  const { data } = await apiClient.get<AsignacionRead[]>(`${BASE}/mis-asignaciones`);
  return data;
}

export async function getAsignaciones(): Promise<AsignacionRead[]> {
  const { data } = await apiClient.get<AsignacionRead[]>(`${BASE}/`);
  return data;
}

export async function postMasiva(payload: AsignacionMasivaRequest): Promise<AsignacionRead[]> {
  const { data } = await apiClient.post<AsignacionRead[]>(`${BASE}/masiva`, sinVacios(payload));
  return data;
}

export async function postClonar(payload: ClonarEquipoRequest): Promise<AsignacionRead[]> {
  const { data } = await apiClient.post<AsignacionRead[]>(`${BASE}/clonar`, sinVacios(payload));
  return data;
}

export async function patchVigencia(payload: VigenciaUpdateRequest): Promise<EquipoVigenciaResponse> {
  const { data } = await apiClient.patch<EquipoVigenciaResponse>(`${BASE}/vigencia`, payload);
  return data;
}

export function getExportarUrl(): string {
  return `${apiClient.defaults.baseURL ?? ""}${BASE}/exportar`;
}
