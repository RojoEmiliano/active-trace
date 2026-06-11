import { apiClient } from "@/shared/services/api";
import type { Factura, FacturaForm } from "../types";

const BASE = "/api/v1/facturas";

export interface FacturaFiltros {
  usuario_id?: string;
  periodo?: string;
  estado?: "pendiente" | "abonada";
}

export async function getFacturas(params?: FacturaFiltros): Promise<Factura[]> {
  const { data } = await apiClient.get<Factura[]>(BASE, { params });
  return data;
}

export async function postFactura(payload: FacturaForm): Promise<Factura> {
  const { data } = await apiClient.post<Factura>(BASE, payload);
  return data;
}

export async function patchFacturaEstado(id: string, estado: "abonada"): Promise<Factura> {
  const { data } = await apiClient.patch<Factura>(`${BASE}/${id}/estado`, { estado });
  return data;
}

export async function deleteFactura(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/${id}`);
}
