import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getMisAsignaciones,
  getAsignaciones,
  postMasiva,
  postClonar,
  patchVigencia,
} from "../services/equiposService";
import type { AsignacionMasivaRequest, ClonarEquipoRequest, VigenciaUpdateRequest } from "../types";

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
