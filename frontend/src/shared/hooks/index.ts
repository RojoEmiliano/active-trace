/**
 * shared/hooks/index.ts — Cross-feature hooks shared across multiple feature modules.
 *
 * These hooks were moved from @/features/admin/hooks/useAdmin because they are
 * consumed by features outside admin (guardias, coordinacion/equipos, finanzas, inbox).
 * The admin hooks file re-exports them for backward compatibility.
 */
import { useQuery } from "@tanstack/react-query";
import { getMaterias } from "@/features/admin/services/materiaService";
import { getCohortes } from "@/features/admin/services/cohorteService";
import {
  getUsuarios,
  type UsuarioFiltros,
} from "@/features/admin/services/usuarioAdminService";

export function useMaterias() {
  return useQuery({ queryKey: ["admin", "materias"], queryFn: getMaterias });
}

export function useCohortes(carreraId?: string) {
  return useQuery({
    queryKey: ["admin", "cohortes", carreraId],
    queryFn: () => getCohortes(carreraId),
  });
}

export function useUsuariosAdmin(params?: UsuarioFiltros, enabled = true) {
  return useQuery({
    queryKey: ["admin", "usuarios", params],
    queryFn: () => getUsuarios(params),
    enabled,
  });
}
