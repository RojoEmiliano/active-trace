import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getGrillaBase,
  postGrillaBase,
  patchGrillaBase,
  deleteGrillaBase,
  getGrillaPlus,
  postGrillaPlus,
  patchGrillaPlus,
  deleteGrillaPlus,
  getLiquidaciones,
  getKpis,
  postCalcular,
  postCerrar,
  getHistorial,
} from "../services/liquidacionService";
import type { SalarioBaseForm, SalarioPlusForm, CalcularPeriodoRequest, CerrarPeriodoRequest } from "../types";

// Grilla base
export function useGrillaBase() {
  return useQuery({ queryKey: ["liquidaciones", "grilla", "base"], queryFn: getGrillaBase });
}

export function useCreateGrillaBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SalarioBaseForm) => postGrillaBase(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "base"] }),
  });
}

export function useUpdateGrillaBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<SalarioBaseForm> }) =>
      patchGrillaBase(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "base"] }),
  });
}

export function useDeleteGrillaBase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteGrillaBase(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "base"] }),
  });
}

// Grilla plus
export function useGrillaPlus() {
  return useQuery({ queryKey: ["liquidaciones", "grilla", "plus"], queryFn: getGrillaPlus });
}

export function useCreateGrillaPlus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: SalarioPlusForm) => postGrillaPlus(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "plus"] }),
  });
}

export function useUpdateGrillaPlus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<SalarioPlusForm> }) =>
      patchGrillaPlus(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "plus"] }),
  });
}

export function useDeleteGrillaPlus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteGrillaPlus(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones", "grilla", "plus"] }),
  });
}

// Liquidaciones del período
export function useLiquidaciones(cohorteId?: string, periodo?: string) {
  return useQuery({
    queryKey: ["liquidaciones", "lista", cohorteId, periodo],
    queryFn: () => getLiquidaciones(cohorteId!, periodo!),
    enabled: !!cohorteId && !!periodo,
  });
}

export function useKpis(cohorteId?: string, periodo?: string) {
  return useQuery({
    queryKey: ["liquidaciones", "kpis", cohorteId, periodo],
    queryFn: () => getKpis(cohorteId!, periodo!),
    enabled: !!cohorteId && !!periodo,
  });
}

export function useCalcularPeriodo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CalcularPeriodoRequest) => postCalcular(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones"] }),
  });
}

export function useCerrarPeriodo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CerrarPeriodoRequest) => postCerrar(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["liquidaciones"] }),
  });
}

// Historial
export function useHistorial(cohorteId?: string) {
  return useQuery({
    queryKey: ["liquidaciones", "historial", cohorteId],
    queryFn: () => getHistorial(cohorteId!),
    enabled: !!cohorteId,
  });
}
