import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getCarreras, postCarrera, patchCarrera } from "../services/carreraService";
import { getCohortes, postCohorte, patchCohorte } from "../services/cohorteService";
import { getMaterias, postMateria, patchMateria } from "../services/materiaService";
import {
  getPrograma,
  postPrograma,
  deletePrograma,
  type ProgramaCreatePayload,
} from "../services/programasService";
import {
  getFechas,
  postFecha,
  patchFecha,
  deleteFecha,
  type FechaFiltros,
  type FechaCreatePayload,
  type FechaUpdatePayload,
} from "../services/fechasAcademicasService";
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

export function useUsuariosAdmin(params?: UsuarioFiltros, enabled = true) {
  return useQuery({
    queryKey: ["admin", "usuarios", params],
    queryFn: () => getUsuarios(params),
    enabled,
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

// Programas
export function usePrograma(materia_id?: string, carrera_id?: string, cohorte_id?: string) {
  return useQuery({
    queryKey: ["admin", "programas", materia_id, carrera_id, cohorte_id],
    queryFn: () => getPrograma(materia_id!, carrera_id!, cohorte_id!),
    enabled: !!materia_id && !!carrera_id && !!cohorte_id,
    retry: false,
  });
}

export function useCreatePrograma() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProgramaCreatePayload) => postPrograma(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "programas"] }),
  });
}

export function useDeletePrograma() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deletePrograma(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "programas"] }),
  });
}

// Fechas académicas
export function useFechasAcademicas(params?: FechaFiltros) {
  return useQuery({
    queryKey: ["admin", "fechas-academicas", params],
    queryFn: () => getFechas(params),
  });
}

export function useCreateFecha() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: FechaCreatePayload) => postFecha(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "fechas-academicas"] }),
  });
}

export function useUpdateFecha() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: FechaUpdatePayload }) =>
      patchFecha(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "fechas-academicas"] }),
  });
}

export function useDeleteFecha() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteFecha(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "fechas-academicas"] }),
  });
}

// Auditoría
export function useAuditoriaLog(params?: AuditFiltros) {
  return useQuery({
    queryKey: ["admin", "auditoria", params],
    queryFn: () => getAuditoriaLog(params),
  });
}
