import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getPerfil, patchPerfil, type PerfilUpdatePayload } from "../services/perfilService";

export function usePerfilQuery() {
  return useQuery({ queryKey: ["perfil"], queryFn: getPerfil });
}

export function useUpdatePerfil() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: PerfilUpdatePayload) => patchPerfil(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["perfil"] }),
  });
}
