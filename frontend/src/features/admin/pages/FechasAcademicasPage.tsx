import { useState, useMemo, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  useCohortes,
  useMaterias,
  useFechasAcademicas,
  useCreateFecha,
  useUpdateFecha,
  useDeleteFecha,
} from "../hooks/useAdmin";
import type { FechaAcademicaData, TipoFecha } from "../services/fechasAcademicasService";
import { apiClient } from "@/shared/services/api";

interface AsignacionRelacion {
  materia_id: string | null;
  cohorte_id: string | null;
}

const TIPOS: TipoFecha[] = ["Parcial", "TP", "Coloquio", "Recuperatorio"];

interface CreateForm {
  materia_id: string;
  cohorte_id: string;
  tipo: TipoFecha | "";
  numero: string;
  fecha: string;
  titulo: string;
  descripcion: string;
  periodo: string;
}

interface EditForm {
  fecha: string;
  titulo: string;
  descripcion: string;
  periodo: string;
}

const CREATE_VACIO: CreateForm = {
  materia_id: "", cohorte_id: "", tipo: "", numero: "1",
  fecha: "", titulo: "", descripcion: "", periodo: "",
};

export function FechasAcademicasPage() {
  const [filtros, setFiltros] = useState<{ materia_id?: string; cohorte_id?: string; tipo?: TipoFecha }>({});
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState<CreateForm>(CREATE_VACIO);
  const [createError, setCreateError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editForm, setEditForm] = useState<EditForm>({ fecha: "", titulo: "", descripcion: "", periodo: "" });

  const { data: materias } = useMaterias();
  const { data: cohortes } = useCohortes();

  const { data: todasAsignaciones } = useQuery<AsignacionRelacion[]>({
    queryKey: ["fechas-academicas", "asignaciones-relaciones"],
    queryFn: async () => {
      const { data } = await apiClient.get<AsignacionRelacion[]>("/api/v1/asignaciones/");
      return data;
    },
    staleTime: 2 * 60 * 1000,
  });

  // Cascada para el formulario de creación
  const createCohortesPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !createForm.materia_id) return null;
    return new Set(
      todasAsignaciones
        .filter(a => a.materia_id === createForm.materia_id && a.cohorte_id)
        .map(a => a.cohorte_id as string)
    );
  }, [todasAsignaciones, createForm.materia_id]);

  const createMateriasPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !createForm.cohorte_id) return null;
    return new Set(
      todasAsignaciones
        .filter(a => a.cohorte_id === createForm.cohorte_id && a.materia_id)
        .map(a => a.materia_id as string)
    );
  }, [todasAsignaciones, createForm.cohorte_id]);

  useEffect(() => {
    if (createForm.materia_id && createMateriasPermitidas && !createMateriasPermitidas.has(createForm.materia_id)) {
      setCreateForm(p => ({ ...p, materia_id: "" }));
    }
  }, [createMateriasPermitidas, createForm.materia_id]);

  useEffect(() => {
    if (createForm.cohorte_id && createCohortesPermitidas && !createCohortesPermitidas.has(createForm.cohorte_id)) {
      setCreateForm(p => ({ ...p, cohorte_id: "" }));
    }
  }, [createCohortesPermitidas, createForm.cohorte_id]);

  // Cascada para la barra de filtros
  const filtroCohortesPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !filtros.materia_id) return null;
    return new Set(
      todasAsignaciones
        .filter(a => a.materia_id === filtros.materia_id && a.cohorte_id)
        .map(a => a.cohorte_id as string)
    );
  }, [todasAsignaciones, filtros.materia_id]);

  const filtroMateriasPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !filtros.cohorte_id) return null;
    return new Set(
      todasAsignaciones
        .filter(a => a.cohorte_id === filtros.cohorte_id && a.materia_id)
        .map(a => a.materia_id as string)
    );
  }, [todasAsignaciones, filtros.cohorte_id]);

  useEffect(() => {
    if (filtros.materia_id && filtroMateriasPermitidas && !filtroMateriasPermitidas.has(filtros.materia_id)) {
      setFiltros(p => ({ ...p, materia_id: undefined }));
    }
  }, [filtroMateriasPermitidas, filtros.materia_id]);

  useEffect(() => {
    if (filtros.cohorte_id && filtroCohortesPermitidas && !filtroCohortesPermitidas.has(filtros.cohorte_id)) {
      setFiltros(p => ({ ...p, cohorte_id: undefined }));
    }
  }, [filtroCohortesPermitidas, filtros.cohorte_id]);

  const createMateriasFiltradas = materias?.filter(m => !createMateriasPermitidas || createMateriasPermitidas.has(m.id)) ?? [];
  const createCohortesFiltradas = cohortes?.filter(c => !createCohortesPermitidas || createCohortesPermitidas.has(c.id)) ?? [];
  const filtroMateriasFiltradas = materias?.filter(m => !filtroMateriasPermitidas || filtroMateriasPermitidas.has(m.id)) ?? [];
  const filtroCohortesFiltradas = cohortes?.filter(c => !filtroCohortesPermitidas || filtroCohortesPermitidas.has(c.id)) ?? [];

  const { data: fechas, isLoading } = useFechasAcademicas(
    Object.keys(filtros).length ? filtros : undefined
  );

  const createMutation = useCreateFecha();
  const updateMutation = useUpdateFecha();
  const deleteMutation = useDeleteFecha();

  function handleCreateField(e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) {
    setCreateForm((p) => ({ ...p, [e.target.name]: e.target.value }));
    setCreateError(null);
  }

  function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setCreateError(null);
    if (!createForm.materia_id || !createForm.cohorte_id || !createForm.tipo || !createForm.fecha || !createForm.titulo) {
      setCreateError("Completá los campos obligatorios.");
      return;
    }
    createMutation.mutate(
      {
        materia_id: createForm.materia_id,
        cohorte_id: createForm.cohorte_id,
        tipo: createForm.tipo as TipoFecha,
        numero: Number(createForm.numero),
        fecha: createForm.fecha,
        titulo: createForm.titulo,
        descripcion: createForm.descripcion || null,
        periodo: createForm.periodo || null,
      },
      {
        onSuccess: () => { setCreateForm(CREATE_VACIO); setShowCreate(false); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setCreateError(detail ?? "Error al crear la fecha.");
        },
      }
    );
  }

  function startEdit(f: FechaAcademicaData) {
    setEditingId(f.id);
    setEditForm({
      fecha: f.fecha,
      titulo: f.titulo,
      descripcion: f.descripcion ?? "",
      periodo: f.periodo ?? "",
    });
  }

  function handleEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editingId) return;
    updateMutation.mutate(
      {
        id: editingId,
        payload: {
          fecha: editForm.fecha || null,
          titulo: editForm.titulo || null,
          descripcion: editForm.descripcion || null,
          periodo: editForm.periodo || null,
        },
      },
      { onSuccess: () => setEditingId(null) }
    );
  }

  function handleDelete(id: string) {
    if (!confirm("¿Eliminar esta fecha académica?")) return;
    deleteMutation.mutate(id);
  }

  return (
    <div className="max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">Fechas Académicas</h1>
          <p className="text-sm text-neutral-500 mt-1">
            Parciales, TPs, coloquios y recuperatorios del tenant.
          </p>
        </div>
        <button onClick={() => { setShowCreate((v) => !v); setCreateError(null); }}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          {showCreate ? "Cancelar" : "Nueva fecha"}
        </button>
      </div>

      {/* Formulario crear */}
      {showCreate && (
        <form onSubmit={handleCreate} className="border border-neutral-200 rounded-lg p-5 mb-5 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nueva fecha académica</h2>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Materia *</label>
              <select name="materia_id" value={createForm.materia_id} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná</option>
                {createMateriasFiltradas.map((m) => <option key={m.id} value={m.id}>{m.nombre}</option>)}
              </select>
              {createMateriasPermitidas !== null && (
                <p className="mt-1 text-xs text-neutral-400">
                  {createMateriasFiltradas.length} disponible{createMateriasFiltradas.length !== 1 ? "s" : ""}
                </p>
              )}
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Cohorte *</label>
              <select name="cohorte_id" value={createForm.cohorte_id} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná</option>
                {createCohortesFiltradas.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
              </select>
              {createCohortesPermitidas !== null && (
                <p className="mt-1 text-xs text-neutral-400">
                  {createCohortesFiltradas.length} disponible{createCohortesFiltradas.length !== 1 ? "s" : ""}
                </p>
              )}
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Tipo *</label>
              <select name="tipo" value={createForm.tipo} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná</option>
                {TIPOS.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Número *</label>
              <input name="numero" type="number" min="1" value={createForm.numero} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Fecha *</label>
              <input name="fecha" type="date" value={createForm.fecha} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Período</label>
              <input name="periodo" value={createForm.periodo} onChange={handleCreateField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Ej: 2026-1" />
            </div>
            <div className="col-span-3">
              <label className="block text-sm font-medium text-neutral-700 mb-1">Título *</label>
              <input name="titulo" value={createForm.titulo} onChange={handleCreateField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Ej: 1er Parcial — Análisis Matemático" />
            </div>
            <div className="col-span-3">
              <label className="block text-sm font-medium text-neutral-700 mb-1">Descripción</label>
              <input name="descripcion" value={createForm.descripcion} onChange={handleCreateField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Información adicional (opcional)" />
            </div>
          </div>
          {createError && <p className="mt-3 text-sm text-red-600">{createError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? "Guardando..." : "Crear fecha"}
            </button>
          </div>
        </form>
      )}

      {/* Filtros */}
      <div className="flex gap-3 mb-4 flex-wrap">
        <select value={filtros.materia_id ?? ""}
          onChange={(e) => setFiltros((p) => ({ ...p, materia_id: e.target.value || undefined }))}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm">
          <option value="">Todas las materias</option>
          {filtroMateriasFiltradas.map((m) => <option key={m.id} value={m.id}>{m.nombre}</option>)}
        </select>
        <select value={filtros.cohorte_id ?? ""}
          onChange={(e) => setFiltros((p) => ({ ...p, cohorte_id: e.target.value || undefined }))}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm">
          <option value="">Todas las cohortes</option>
          {filtroCohortesFiltradas.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
        </select>
        <select value={filtros.tipo ?? ""}
          onChange={(e) => setFiltros((p) => ({ ...p, tipo: (e.target.value as TipoFecha) || undefined }))}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm">
          <option value="">Todos los tipos</option>
          {TIPOS.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando...</p>}

      {!isLoading && (fechas ?? []).length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay fechas académicas registradas.</p>
      )}

      {!isLoading && (fechas ?? []).length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Tipo</th>
                <th className="px-4 py-3 text-left font-medium">Nro</th>
                <th className="px-4 py-3 text-left font-medium">Título</th>
                <th className="px-4 py-3 text-left font-medium">Fecha</th>
                <th className="px-4 py-3 text-left font-medium">Período</th>
                <th className="px-4 py-3 text-left font-medium">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {fechas!.map((f) =>
                editingId === f.id ? (
                  <tr key={f.id} className="bg-blue-50">
                    <td colSpan={6} className="px-4 py-3">
                      <form onSubmit={handleEdit} className="flex gap-3 items-end flex-wrap">
                        <div>
                          <label className="block text-xs text-neutral-600 mb-1">Fecha</label>
                          <input type="date" value={editForm.fecha}
                            onChange={(e) => setEditForm((p) => ({ ...p, fecha: e.target.value }))}
                            className="border border-neutral-300 rounded px-2 py-1 text-sm" />
                        </div>
                        <div>
                          <label className="block text-xs text-neutral-600 mb-1">Título</label>
                          <input value={editForm.titulo}
                            onChange={(e) => setEditForm((p) => ({ ...p, titulo: e.target.value }))}
                            className="border border-neutral-300 rounded px-2 py-1 text-sm w-48" />
                        </div>
                        <div>
                          <label className="block text-xs text-neutral-600 mb-1">Período</label>
                          <input value={editForm.periodo}
                            onChange={(e) => setEditForm((p) => ({ ...p, periodo: e.target.value }))}
                            className="border border-neutral-300 rounded px-2 py-1 text-sm w-24"
                            placeholder="2026-1" />
                        </div>
                        <button type="submit" disabled={updateMutation.isPending}
                          className="px-3 py-1.5 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50">
                          {updateMutation.isPending ? "..." : "Guardar"}
                        </button>
                        <button type="button" onClick={() => setEditingId(null)}
                          className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50">
                          Cancelar
                        </button>
                      </form>
                    </td>
                  </tr>
                ) : (
                  <tr key={f.id} className="hover:bg-neutral-50">
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                        f.tipo === "Parcial" ? "bg-blue-100 text-blue-700" :
                        f.tipo === "Coloquio" ? "bg-purple-100 text-purple-700" :
                        f.tipo === "TP" ? "bg-green-100 text-green-700" :
                        "bg-orange-100 text-orange-700"
                      }`}>{f.tipo}</span>
                    </td>
                    <td className="px-4 py-3 text-neutral-500">{f.numero}</td>
                    <td className="px-4 py-3 text-neutral-800">{f.titulo}</td>
                    <td className="px-4 py-3 text-neutral-500">{f.fecha}</td>
                    <td className="px-4 py-3 text-neutral-500">{f.periodo ?? "—"}</td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        <button onClick={() => startEdit(f)}
                          className="text-sm text-blue-600 hover:underline">Editar</button>
                        <button onClick={() => handleDelete(f.id)}
                          disabled={deleteMutation.isPending}
                          className="text-sm text-red-500 hover:underline disabled:opacity-50">Eliminar</button>
                      </div>
                    </td>
                  </tr>
                )
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
