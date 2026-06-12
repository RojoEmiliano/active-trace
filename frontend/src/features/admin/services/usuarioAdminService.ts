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

export async function postUsuario(payload: UsuarioCreatePayload): Promise<UsuarioAdmin> {
  const { data } = await apiClient.post<UsuarioAdmin>(BASE + "/", payload);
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
