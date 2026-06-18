import { useState, useMemo, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  useCarreras,
  useCohortes,
  useMaterias,
  usePrograma,
  useCreatePrograma,
  useDeletePrograma,
} from "../hooks/useAdmin";
import { apiClient } from "@/shared/services/api";

interface AsignacionRelacion {
  materia_id: string | null;
  carrera_id: string | null;
  cohorte_id: string | null;
}

interface CreateForm {
  titulo: string;
  referencia_archivo: string;
}

const FORM_VACIO: CreateForm = { titulo: "", referencia_archivo: "" };

export function ProgramasPage() {
  const [materiaId, setMateriaId] = useState("");
  const [carreraId, setCarreraId] = useState("");
  const [cohorteId, setCohorteId] = useState("");
  const [consultado, setConsultado] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<CreateForm>(FORM_VACIO);
  const [formError, setFormError] = useState<string | null>(null);

  const { data: materias } = useMaterias();
  const { data: carreras } = useCarreras();
  const { data: cohortes } = useCohortes();

  // Fetch all asignaciones to derive materia ↔ carrera ↔ cohorte relationships.
  // Uses /api/v1/asignaciones/ (requires estructura:gestionar, which admin has).
  // We bypass the shared hook's enabled-guard since we always need the full set.
  const { data: todasAsignaciones } = useQuery<AsignacionRelacion[]>({
    queryKey: ["programas", "asignaciones-relaciones"],
    queryFn: async () => {
      const { data } = await apiClient.get<AsignacionRelacion[]>("/api/v1/asignaciones/");
      return data;
    },
    staleTime: 2 * 60 * 1000,
  });

  // Materias disponibles: filtradas por carrera y/o cohorte seleccionadas
  const materiasPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || (!carreraId && !cohorteId)) return null;
    return new Set(
      todasAsignaciones
        .filter(a =>
          (!carreraId || a.carrera_id === carreraId) &&
          (!cohorteId || a.cohorte_id === cohorteId)
        )
        .map(a => a.materia_id)
        .filter((id): id is string => !!id)
    );
  }, [todasAsignaciones, carreraId, cohorteId]);

  // Carreras disponibles: filtradas por materia y/o cohorte seleccionadas
  const carrerasPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || (!materiaId && !cohorteId)) return null;
    return new Set(
      todasAsignaciones
        .filter(a =>
          (!materiaId || a.materia_id === materiaId) &&
          (!cohorteId || a.cohorte_id === cohorteId)
        )
        .map(a => a.carrera_id)
        .filter((id): id is string => !!id)
    );
  }, [todasAsignaciones, materiaId, cohorteId]);

  // Cohortes disponibles: filtradas por materia y/o carrera seleccionadas
  const cohortesPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || (!materiaId && !carreraId)) return null;
    return new Set(
      todasAsignaciones
        .filter(a =>
          (!materiaId || a.materia_id === materiaId) &&
          (!carreraId || a.carrera_id === carreraId)
        )
        .map(a => a.cohorte_id)
        .filter((id): id is string => !!id)
    );
  }, [todasAsignaciones, materiaId, carreraId]);

  // Si la selección actual ya no está en el conjunto permitido, la limpiamos
  useEffect(() => {
    if (materiaId && materiasPermitidas && !materiasPermitidas.has(materiaId)) {
      setMateriaId("");
      setConsultado(false);
    }
  }, [materiasPermitidas, materiaId]);

  useEffect(() => {
    if (carreraId && carrerasPermitidas && !carrerasPermitidas.has(carreraId)) {
      setCarreraId("");
      setConsultado(false);
    }
  }, [carrerasPermitidas, carreraId]);

  useEffect(() => {
    if (cohorteId && cohortesPermitidas && !cohortesPermitidas.has(cohorteId)) {
      setCohorteId("");
      setConsultado(false);
    }
  }, [cohortesPermitidas, cohorteId]);

  const materiasFiltradas = materias?.filter(m => !materiasPermitidas || materiasPermitidas.has(m.id)) ?? [];
  const carrerasFiltradas = carreras?.filter(c => !carrerasPermitidas || carrerasPermitidas.has(c.id)) ?? [];
  const cohortesFiltradas = cohortes?.filter(c => !cohortesPermitidas || cohortesPermitidas.has(c.id)) ?? [];

  const {
    data: programa,
    isLoading,
    isError,
    error,
  } = usePrograma(
    consultado ? materiaId : undefined,
    consultado ? carreraId : undefined,
    consultado ? cohorteId : undefined
  );

  const createMutation = useCreatePrograma();
  const deleteMutation = useDeletePrograma();

  const noEncontrado =
    consultado && isError && (error as { response?: { status?: number } })?.response?.status === 404;

  function handleConsultar(e: React.FormEvent) {
    e.preventDefault();
    if (!materiaId || !carreraId || !cohorteId) return;
    setConsultado(true);
    setShowForm(false);
    setFormError(null);
  }

  function handleField(e: React.ChangeEvent<HTMLInputElement>) {
    setForm((p) => ({ ...p, [e.target.name]: e.target.value }));
    setFormError(null);
  }

  function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!form.titulo || !form.referencia_archivo) {
      setFormError("Título y URL del documento son obligatorios.");
      return;
    }
    createMutation.mutate(
      { materia_id: materiaId, carrera_id: carreraId, cohorte_id: cohorteId, ...form },
      {
        onSuccess: () => { setForm(FORM_VACIO); setShowForm(false); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setFormError(detail ?? "Error al guardar el programa.");
        },
      }
    );
  }

  function handleDelete(id: string) {
    if (!confirm("¿Eliminar el programa activo? Esta acción es reversible (soft delete).")) return;
    deleteMutation.mutate(id);
  }

  return (
    <div className="max-w-3xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Programas de Materias</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Consultá y gestioná el programa oficial por combinación materia + carrera + cohorte.
        </p>
      </div>

      {/* Filtros */}
      <form onSubmit={handleConsultar} className="border border-neutral-200 rounded-lg p-5 mb-5">
        <h2 className="text-sm font-semibold text-neutral-700 mb-4">Seleccionar combinación</h2>
        <div className="grid grid-cols-3 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1">Materia *</label>
            <select value={materiaId} onChange={(e) => { setMateriaId(e.target.value); setConsultado(false); }}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" required>
              <option value="">Seleccioná</option>
              {materiasFiltradas.map((m) => <option key={m.id} value={m.id}>{m.nombre}</option>)}
            </select>
            {materiasPermitidas !== null && (
              <p className="text-xs text-neutral-400 mt-1">
                {materiasFiltradas.length} disponible{materiasFiltradas.length !== 1 ? "s" : ""}
              </p>
            )}
          </div>
          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1">Carrera *</label>
            <select value={carreraId} onChange={(e) => { setCarreraId(e.target.value); setConsultado(false); }}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" required>
              <option value="">Seleccioná</option>
              {carrerasFiltradas.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
            </select>
            {carrerasPermitidas !== null && (
              <p className="text-xs text-neutral-400 mt-1">
                {carrerasFiltradas.length} disponible{carrerasFiltradas.length !== 1 ? "s" : ""}
              </p>
            )}
          </div>
          <div>
            <label className="block text-sm font-medium text-neutral-700 mb-1">Cohorte *</label>
            <select value={cohorteId} onChange={(e) => { setCohorteId(e.target.value); setConsultado(false); }}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" required>
              <option value="">Seleccioná</option>
              {cohortesFiltradas.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
            </select>
            {cohortesPermitidas !== null && (
              <p className="text-xs text-neutral-400 mt-1">
                {cohortesFiltradas.length} disponible{cohortesFiltradas.length !== 1 ? "s" : ""}
              </p>
            )}
          </div>
        </div>
        <button type="submit"
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Consultar
        </button>
      </form>

      {/* Resultado */}
      {consultado && isLoading && (
        <p className="text-sm text-neutral-400 py-4 text-center">Buscando programa...</p>
      )}

      {consultado && noEncontrado && (
        <div className="border border-neutral-200 rounded-lg p-5 bg-neutral-50 text-center">
          <p className="text-sm text-neutral-500 mb-3">No hay programa activo para esta combinación.</p>
          <button onClick={() => setShowForm(true)}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
            Cargar programa
          </button>
        </div>
      )}

      {consultado && !isLoading && !isError && programa && (
        <div className="border border-neutral-200 rounded-lg p-5">
          <div className="flex items-start justify-between mb-3">
            <h2 className="text-sm font-semibold text-neutral-700">Programa activo</h2>
            <div className="flex gap-2">
              <button onClick={() => setShowForm(true)}
                className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50">
                Reemplazar
              </button>
              <button onClick={() => handleDelete(programa.id)}
                disabled={deleteMutation.isPending}
                className="px-3 py-1.5 border border-red-200 text-red-600 rounded text-sm hover:bg-red-50 disabled:opacity-50">
                Eliminar
              </button>
            </div>
          </div>
          <div className="space-y-2 text-sm">
            <p><span className="text-neutral-500">Título:</span> <span className="font-medium text-neutral-800">{programa.titulo}</span></p>
            <p><span className="text-neutral-500">Referencia:</span>{" "}
              <a href={programa.referencia_archivo} target="_blank" rel="noopener noreferrer"
                className="text-blue-600 hover:underline break-all">{programa.referencia_archivo}</a>
            </p>
            <p><span className="text-neutral-500">Cargado:</span>{" "}
              <span className="text-neutral-700">{new Date(programa.cargado_at).toLocaleDateString("es-AR")}</span>
            </p>
          </div>
        </div>
      )}

      {/* Formulario cargar */}
      {showForm && (
        <form onSubmit={handleCreate} className="border border-blue-200 rounded-lg p-5 mt-4 bg-blue-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">
            {programa ? "Reemplazar programa" : "Cargar programa"}
          </h2>
          <div className="space-y-3">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Título *</label>
              <input name="titulo" value={form.titulo} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Ej: Programa 2026 - Análisis Matemático" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">URL del documento *</label>
              <input name="referencia_archivo" value={form.referencia_archivo} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="https://drive.google.com/..." />
            </div>
          </div>
          {formError && <p className="mt-3 text-sm text-red-600">{formError}</p>}
          <div className="mt-4 flex gap-2">
            <button type="submit" disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? "Guardando..." : "Guardar"}
            </button>
            <button type="button" onClick={() => { setShowForm(false); setFormError(null); }}
              className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50">
              Cancelar
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
