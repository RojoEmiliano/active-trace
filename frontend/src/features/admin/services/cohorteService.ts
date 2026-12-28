import { apiClient } from "@/shared/services/api";
import { sinVacios, vaciosANull } from "@/shared/utils/payload";
import type { Cohorte, CohorteForm } from "../types";

const BASE = "/api/v1/admin/cohortes";

export async function getCohortes(carreraId?: string): Promise<Cohorte[]> {
  const params = carreraId ? { carrera_id: carreraId } : {};
  const { data } = await apiClient.get<Cohorte[]>(BASE, { params });
  return data;
}

export async function postCohorte(payload: Omit<CohorteForm, "estado">): Promise<Cohorte> {
  const { data } = await apiClient.post<Cohorte>(BASE, sinVacios(payload));
  return data;
}

export async function patchCohorte(id: string, payload: Partial<Omit<CohorteForm, "carrera_id">>): Promise<Cohorte> {
  const { data } = await apiClient.patch<Cohorte>(`${BASE}/${id}`, vaciosANull(payload));
  return data;
}
