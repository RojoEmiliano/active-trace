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
import { apiClient } from "@/shared/services/api";

export interface AsignacionMe {
  id: string;
  usuario_id: string;
  rol_id: string;
  materia_id: string | null;
  carrera_id: string | null;
  cohorte_id: string | null;
  comisiones: string[];
  desde: string;
  hasta: string | null;
  estado_vigencia: string;
}

export interface AsignacionConNombres {
  id: string;
  usuario_id: string;
  usuario_nombre: string;
  usuario_apellidos: string;
  rol_id: string;
  rol_nombre: string;
  desde: string;
  hasta: string | null;
  materia_id: string | null;
  materia_nombre: string | null;
  carrera_id: string | null;
  cohorte_id: string | null;
  comisiones: string[];
  estado_vigencia: string;
}

export interface AsignacionFiltros {
  rol_id?: string;
  materia_id?: string;
  carrera_id?: string;
  vigentes_only?: boolean;
}

async function getMisAsignaciones(): Promise<AsignacionMe[]> {
  const { data } = await apiClient.get<AsignacionMe[]>("/api/v1/asignaciones/me");
  return data;
}

async function getAsignaciones(params?: AsignacionFiltros): Promise<AsignacionConNombres[]> {
  const { data } = await apiClient.get<AsignacionConNombres[]>("/api/v1/asignaciones/", { params });
  return data;
}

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

export function useMisAsignaciones() {
  return useQuery({
    queryKey: ["asignaciones", "me"],
    queryFn: getMisAsignaciones,
  });
}

export function useAsignaciones(params?: AsignacionFiltros) {
  return useQuery({
    queryKey: ["asignaciones", "lista", params],
    queryFn: () => getAsignaciones(params),
    enabled: !!(params?.carrera_id || params?.materia_id || params?.rol_id),
  });
}
