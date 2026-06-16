/**
 * features/comision/hooks/useAnalisis.ts
 *
 * TanStack Query hooks for ranking and notas-finales endpoints.
 */
import { useQuery } from "@tanstack/react-query";
import { getRanking, getNotasFinales } from "../services/analisisService";

export function useRanking(cohorteId: string, materiaId: string) {
  return useQuery({
    queryKey: ["ranking", cohorteId, materiaId],
    queryFn: () => getRanking({ cohorteId, materiaId }),
    enabled: Boolean(cohorteId && materiaId),
  });
}

export function useNotasFinales(cohorteId: string, materiaId: string) {
  return useQuery({
    queryKey: ["notas-finales", cohorteId, materiaId],
    queryFn: () => getNotasFinales({ cohorteId, materiaId }),
    enabled: Boolean(cohorteId && materiaId),
  });
}
