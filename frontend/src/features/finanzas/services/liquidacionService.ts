import { apiClient } from "@/shared/services/api";
import { sinVacios, vaciosANull } from "@/shared/utils/payload";
import type {
  SalarioBase,
  SalarioBaseForm,
  SalarioPlus,
  SalarioPlusForm,
  Liquidacion,
  KpisLiquidacion,
  HistorialPeriodo,
  CalcularPeriodoRequest,
  CerrarPeriodoRequest,
} from "../types";

const BASE = "/api/v1/liquidaciones";

// Grilla base
export async function getGrillaBase(): Promise<SalarioBase[]> {
  const { data } = await apiClient.get<SalarioBase[]>(`${BASE}/grilla/base`);
  return data;
}

export async function postGrillaBase(payload: SalarioBaseForm): Promise<SalarioBase> {
  const { data } = await apiClient.post<SalarioBase>(`${BASE}/grilla/base`, sinVacios(payload));
  return data;
}

export async function patchGrillaBase(id: string, payload: Partial<SalarioBaseForm>): Promise<SalarioBase> {
  const { data } = await apiClient.patch<SalarioBase>(`${BASE}/grilla/base/${id}`, vaciosANull(payload));
  return data;
}

export async function deleteGrillaBase(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/grilla/base/${id}`);
}

// Grilla plus
export async function getGrillaPlus(): Promise<SalarioPlus[]> {
  const { data } = await apiClient.get<SalarioPlus[]>(`${BASE}/grilla/plus`);
  return data;
}

export async function postGrillaPlus(payload: SalarioPlusForm): Promise<SalarioPlus> {
  const { data } = await apiClient.post<SalarioPlus>(`${BASE}/grilla/plus`, sinVacios(payload));
  return data;
}

export async function patchGrillaPlus(id: string, payload: Partial<SalarioPlusForm>): Promise<SalarioPlus> {
  const { data } = await apiClient.patch<SalarioPlus>(`${BASE}/grilla/plus/${id}`, vaciosANull(payload));
  return data;
}

export async function deleteGrillaPlus(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/grilla/plus/${id}`);
}

// Liquidaciones
export async function getLiquidaciones(cohorteId: string, periodo: string, usuarioId?: string): Promise<Liquidacion[]> {
  const params: Record<string, string> = { cohorte_id: cohorteId, periodo };
  if (usuarioId) params["usuario_id"] = usuarioId;
  const { data } = await apiClient.get<Liquidacion[]>(BASE, { params });
  return data;
}

export async function getKpis(cohorteId: string, periodo: string): Promise<KpisLiquidacion> {
  const { data } = await apiClient.get<KpisLiquidacion>(`${BASE}/kpis`, {
    params: { cohorte_id: cohorteId, periodo },
  });
  return data;
}

export async function postCalcular(payload: CalcularPeriodoRequest): Promise<Liquidacion[]> {
  const { data } = await apiClient.post<Liquidacion[]>(`${BASE}/calcular`, payload);
  return data;
}

export async function postCerrar(payload: CerrarPeriodoRequest): Promise<void> {
  await apiClient.post(`${BASE}/cerrar`, payload);
}

// Historial
export async function getHistorial(cohorteId: string): Promise<HistorialPeriodo[]> {
  const { data } = await apiClient.get<HistorialPeriodo[]>(`${BASE}/historial`, {
    params: { cohorte_id: cohorteId },
  });
  return data;
}
