import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getCarreras, postCarrera, patchCarrera } from "../services/carreraService";
import { getCohortes, postCohorte, patchCohorte } from "../services/cohorteService";
import { getMaterias, postMateria, patchMateria } from "../services/materiaService";
import {
  getUsuarios,
  getUsuarioById,
  postUsuario,
  patchUsuario,
  patchUsuarioEstado,
  patchUsuarioFacturador,
  type UsuarioFiltros,
  type UsuarioCreatePayload,
  type UsuarioUpdatePayload,
} from "../services/usuarioAdminService";
import { getAuditoriaLog } from "../services/auditoriaService";
import type { CarreraForm, CohorteForm, MateriaForm, AuditFiltros } from "../types";

// Carreras
export function useCarreras() {
  return useQuery({ queryKey: ["admin", "carreras"], queryFn: getCarreras });
}

export function useCreateCarrera() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CarreraForm) => postCarrera(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "carreras"] }),
  });
}

export function useUpdateCarrera() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<CarreraForm> }) =>
      patchCarrera(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "carreras"] }),
  });
}

// Cohortes
export function useCohortes(carreraId?: string) {
  return useQuery({
    queryKey: ["admin", "cohortes", carreraId],
    queryFn: () => getCohortes(carreraId),
  });
}

export function useCreateCohorte() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CohorteForm) => postCohorte(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "cohortes"] }),
  });
}

export function useUpdateCohorte() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<CohorteForm> }) =>
      patchCohorte(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "cohortes"] }),
  });
}

// Materias
export function useMaterias() {
  return useQuery({ queryKey: ["admin", "materias"], queryFn: getMaterias });
}

export function useCreateMateria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: MateriaForm) => postMateria(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "materias"] }),
  });
}

export function useUpdateMateria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<MateriaForm> }) =>
      patchMateria(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "materias"] }),
  });
}

// Usuarios
export function useCreateUsuario() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: UsuarioCreatePayload) => postUsuario(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "usuarios"] }),
  });
}

export function useUsuarioAdminById(id: string | null) {
  return useQuery({
    queryKey: ["admin", "usuarios", id],
    queryFn: () => getUsuarioById(id!),
    enabled: !!id,
  });
}

export function useUpdateUsuario() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: UsuarioUpdatePayload }) =>
      patchUsuario(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "usuarios"] }),
  });
}

export function useUsuariosAdmin(params?: UsuarioFiltros) {
  return useQuery({
    queryKey: ["admin", "usuarios", params],
    queryFn: () => getUsuarios(params),
  });
}

export function useUpdateUsuarioEstado() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, estado }: { id: string; estado: "activo" | "inactivo" }) =>
      patchUsuarioEstado(id, estado),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "usuarios"] }),
  });
}

export function useUpdateUsuarioFacturador() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, facturador }: { id: string; facturador: boolean }) =>
      patchUsuarioFacturador(id, facturador),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "usuarios"] }),
  });
}

// Auditoría
export function useAuditoriaLog(params?: AuditFiltros) {
  return useQuery({
    queryKey: ["admin", "auditoria", params],
    queryFn: () => getAuditoriaLog(params),
  });
}
