/**
 * features/comision/hooks/useComunicaciones.ts
 *
 * TanStack Query hooks for comunicaciones: list, create, and estado polling.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchComunicaciones,
  crearComunicaciones,
  fetchEstadoComunicacion,
} from "../services/comunicacionesService";
import type { CrearComunicacionRequest } from "../types";

export function useComunicaciones(materiaId: string) {
  return useQuery({
    queryKey: ["comunicaciones", materiaId],
    queryFn: () => fetchComunicaciones(materiaId),
    enabled: !!materiaId,
  });
}

export function useCrearComunicaciones(materiaId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: CrearComunicacionRequest) =>
      crearComunicaciones(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ["comunicaciones", materiaId],
      });
    },
  });
}

export function useEstadoComunicacion(id: string, enabled = true) {
  return useQuery({
    queryKey: ["comunicacion-estado", id],
    queryFn: () => fetchEstadoComunicacion(id),
    enabled: enabled && !!id,
    refetchInterval: 5000, // poll every 5s while enabled
  });
}
