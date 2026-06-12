import { apiClient } from "@/shared/services/api";
import type { UsuarioAdmin } from "../types";

const BASE = "/api/v1/admin/usuarios";

export interface UsuarioFiltros {
  search?: string;
  estado?: "activo" | "inactivo";
}

export interface UsuarioCreatePayload {
  email: string;
  password: string;
  nombre?: string;
  apellidos?: string;
  regional?: string;
  legajo?: string;
  facturador?: boolean;
}

export interface UsuarioAdminDetail extends UsuarioAdmin {
  banco: string | null;
  regional: string | null;
  legajo: string | null;
  legajo_profesional: string | null;
  dni: string | null;
  cuil: string | null;
  cbu: string | null;
  alias_cbu: string | null;
}

export async function postUsuario(payload: UsuarioCreatePayload): Promise<UsuarioAdmin> {
  const { data } = await apiClient.post<UsuarioAdmin>(BASE + "/", payload);
  return data;
}

export async function getUsuarioById(id: string): Promise<UsuarioAdminDetail> {
  const { data } = await apiClient.get<UsuarioAdminDetail>(`${BASE}/${id}`);
  return data;
}

export interface UsuarioUpdatePayload {
  nombre?: string;
  apellidos?: string;
  banco?: string;
  regional?: string;
  legajo?: string;
  legajo_profesional?: string;
  facturador?: boolean;
  dni?: string;
  cuil?: string;
  cbu?: string;
  alias_cbu?: string;
}

export async function patchUsuario(id: string, payload: UsuarioUpdatePayload): Promise<UsuarioAdmin> {
  const { data } = await apiClient.patch<UsuarioAdmin>(`${BASE}/${id}`, payload);
  return data;
}

export async function getUsuarios(params?: UsuarioFiltros): Promise<UsuarioAdmin[]> {
  const { data } = await apiClient.get<UsuarioAdmin[]>(BASE, { params });
  return data;
}

export async function patchUsuarioEstado(
  id: string,
  estado: "activo" | "inactivo"
): Promise<UsuarioAdmin> {
  const { data } = await apiClient.patch<UsuarioAdmin>(`${BASE}/${id}`, { estado });
  return data;
}

export async function patchUsuarioFacturador(
  id: string,
  facturador: boolean
): Promise<UsuarioAdmin> {
  const { data } = await apiClient.patch<UsuarioAdmin>(`${BASE}/${id}`, { facturador });
  return data;
}
