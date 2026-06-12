import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getMisAsignaciones,
  getAsignaciones,
  getRoles,
  postAsignacion,
  postMasiva,
  postClonar,
  patchVigencia,
  type AsignacionCreatePayload,
} from "../services/equiposService";
import type { AsignacionMasivaRequest, ClonarEquipoRequest, VigenciaUpdateRequest } from "../types";

export function useRoles() {
  return useQuery({ queryKey: ["equipos", "roles"], queryFn: getRoles });
}

export function useCrearAsignacion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AsignacionCreatePayload) => postAsignacion(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["equipos"] }),
  });
}

export function useMisAsignaciones() {
  return useQuery({
    queryKey: ["equipos", "mis-asignaciones"],
    queryFn: getMisAsignaciones,
  });
}

export function useAsignaciones() {
  return useQuery({
    queryKey: ["equipos", "all"],
    queryFn: getAsignaciones,
  });
}

export function useMasivaAsignacion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AsignacionMasivaRequest) => postMasiva(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["equipos"] }),
  });
}

export function useClonarEquipo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ClonarEquipoRequest) => postClonar(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["equipos"] }),
  });
}

export function useUpdateVigencia() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: VigenciaUpdateRequest) => patchVigencia(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["equipos"] }),
  });
}
