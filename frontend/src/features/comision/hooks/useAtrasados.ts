/**
 * features/comision/hooks/useAtrasados.ts
 *
 * TanStack Query hook for fetching alumnos atrasados.
 */
import { useQuery } from "@tanstack/react-query";
import { fetchAtrasados } from "../services/atrasadosService";

export function useAtrasados(materiaId: string, cohorteId?: string) {
  return useQuery({
    queryKey: ["atrasados", materiaId, cohorteId],
    queryFn: () => fetchAtrasados(materiaId, cohorteId),
    enabled: !!materiaId,
  });
}
