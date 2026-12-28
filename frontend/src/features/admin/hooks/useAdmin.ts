import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getCarreras, postCarrera, patchCarrera } from "../services/carreraService";
import { postCohorte, patchCohorte } from "../services/cohorteService";
import { postMateria, patchMateria } from "../services/materiaService";
// Re-exports for backward compatibility — primary definitions moved to @/shared/hooks
export { useMaterias, useCohortes, useUsuariosAdmin } from "@/shared/hooks";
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
  getUsuarioById,
  postUsuario,
  patchUsuario,
  patchUsuarioEstado,
  patchUsuarioFacturador,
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
    mutationFn: (payload: Omit<CarreraForm, "estado">) => postCarrera(payload),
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

export function useCreateCohorte() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Omit<CohorteForm, "estado">) => postCohorte(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "cohortes"] }),
  });
}

export function useUpdateCohorte() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<Omit<CohorteForm, "carrera_id">> }) =>
      patchCohorte(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "cohortes"] }),
  });
}

export function useCreateMateria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Omit<MateriaForm, "estado">) => postMateria(payload),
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
