import { apiClient } from "@/shared/services/api";

export interface PerfilData {
  id: string;
  email: string;
  nombre: string | null;
  apellidos: string | null;
  banco: string | null;
  regional: string | null;
  legajo: string | null;
  legajo_profesional: string | null;
  facturador: boolean;
  cuil: string | null;
  dni: string | null;
  cbu: string | null;
  alias_cbu: string | null;
}

export interface PerfilUpdatePayload {
  nombre?: string | null;
  apellidos?: string | null;
  banco?: string | null;
  regional?: string | null;
  legajo?: string | null;
  legajo_profesional?: string | null;
  facturador?: boolean;
  cbu?: string | null;
  alias_cbu?: string | null;
}

export async function getPerfil(): Promise<PerfilData> {
  const { data } = await apiClient.get<PerfilData>("/api/v1/perfil");
  return data;
}

export async function patchPerfil(payload: PerfilUpdatePayload): Promise<PerfilData> {
  const { data } = await apiClient.patch<PerfilData>("/api/v1/perfil", payload);
  return data;
}
