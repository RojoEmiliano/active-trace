import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getGuardias,
  postGuardia,
  type GuardiaFiltros,
  type GuardiaCreatePayload,
} from "../services/guardiasService";

export function useGuardiasQuery(params?: GuardiaFiltros) {
  return useQuery({
    queryKey: ["guardias", params],
    queryFn: () => getGuardias(params),
  });
}

export function useCreateGuardia() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: GuardiaCreatePayload) => postGuardia(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["guardias"] }),
  });
}
