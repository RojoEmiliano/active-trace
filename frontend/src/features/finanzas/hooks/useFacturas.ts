import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getFacturas,
  postFactura,
  patchFacturaEstado,
  deleteFactura,
  type FacturaFiltros,
} from "../services/facturaService";
import type { FacturaForm } from "../types";

export function useFacturas(params?: FacturaFiltros) {
  return useQuery({
    queryKey: ["facturas", params],
    queryFn: () => getFacturas(params),
  });
}

export function useCreateFactura() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: FacturaForm) => postFactura(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facturas"] }),
  });
}

export function useMarcarAbonada() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => patchFacturaEstado(id, "abonada"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facturas"] }),
  });
}

export function useDeleteFactura() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteFactura(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facturas"] }),
  });
}
