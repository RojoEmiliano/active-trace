import { useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { Carrera } from "../types";
import { useCohortes, useAsignaciones, useMaterias } from "@/shared/hooks";
import { useCrearAsignacion, useRoles, useAsignaciones as useEquipoAsignaciones } from "@/features/coordinacion/equipos/hooks/useEquipos";

interface AsignarFormProps {
  carreraId: string;
  cohorteId: string;
  onClose: () => void;
}

const ROLES_DOCENTES = ["TUTOR", "PROFESOR"];

function AsignarForm({ carreraId, cohorteId, onClose }: AsignarFormProps) {
  const { data: roles } = useRoles();
  const { data: materias } = useMaterias();
  const { data: todasAsignaciones } = useEquipoAsignaciones();
  const crearMutation = useCrearAsignacion();
  const qc = useQueryClient();

  const docentes = useMemo(() => {
    const seen = new Set<string>();
    const result: Array<{ id: string; nombre: string; apellidos: string }> = [];
    for (const a of todasAsignaciones ?? []) {
      if (!a.usuario_id || !a.rol_nombre) continue;
      if (!ROLES_DOCENTES.includes(a.rol_nombre.toUpperCase())) continue;
      if (seen.has(a.usuario_id)) continue;
      seen.add(a.usuario_id);
      result.push({ id: a.usuario_id, nombre: a.usuario_nombre ?? "", apellidos: a.usuario_apellidos ?? "" });
    }
    return result.sort((a, b) => a.apellidos.localeCompare(b.apellidos));
  }, [todasAsignaciones]);

  const [form, setForm] = useState({
    usuario_id: "",
    rol_id: "",
    materia_id: "",
    desde: new Date().toISOString().slice(0, 10),
  });

  function set(field: keyof typeof form, value: string) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    crearMutation.mutate(
      {
        usuario_id: form.usuario_id || undefined,
        rol_id: form.rol_id || undefined,
        materia_id: form.materia_id,
        carrera_id: carreraId,
        cohorte_id: cohorteId,
        desde: form.desde,
      },
      {
        onSuccess: () => {
          void qc.invalidateQueries({ queryKey: ["asignaciones", "lista"] });
          onClose();
        },
      }
    );
  }

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="px-4 py-3 bg-violet-50 border-t border-violet-100 space-y-3">
      <p className="text-xs font-semibold text-violet-700">Agregar materia a cohorte</p>
      <div className="grid grid-cols-2 gap-2">
        <div className="col-span-2">
          <label className="block text-xs text-neutral-600 mb-1">
            Materia <span className="text-red-500">*</span>
          </label>
          <select
            className="w-full border border-neutral-300 rounded px-2 py-1.5 text-xs bg-white"
            value={form.materia_id}
            onChange={(e) => set("materia_id", e.target.value)}
            required
          >
            <option value="">Seleccionar…</option>
            {materias?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.nombre}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-neutral-600 mb-1">Docente <span className="text-neutral-400">(opcional)</span></label>
          <select
            className="w-full border border-neutral-300 rounded px-2 py-1.5 text-xs bg-white"
            value={form.usuario_id}
            onChange={(e) => set("usuario_id", e.target.value)}
          >
            <option value="">Sin asignar</option>
            {docentes.map((d) => (
              <option key={d.id} value={d.id}>
                {d.apellidos}, {d.nombre}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-neutral-600 mb-1">Rol <span className="text-neutral-400">(opcional)</span></label>
          <select
            className="w-full border border-neutral-300 rounded px-2 py-1.5 text-xs bg-white"
            value={form.rol_id}
            onChange={(e) => set("rol_id", e.target.value)}
          >
            <option value="">Sin asignar</option>
            {roles?.map((r) => (
              <option key={r.id} value={r.id}>
                {r.nombre}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-neutral-600 mb-1">Desde</label>
          <input
            type="date"
            className="w-full border border-neutral-300 rounded px-2 py-1.5 text-xs"
            value={form.desde}
            onChange={(e) => set("desde", e.target.value)}
            required
          />
        </div>
      </div>
      <div className="flex items-center gap-2 justify-end">
        <button
          type="button"
          onClick={onClose}
          className="px-3 py-1.5 text-xs border border-neutral-300 rounded hover:bg-neutral-50"
        >
          Cancelar
        </button>
        <button
          type="submit"
          disabled={crearMutation.isPending}
          className="px-3 py-1.5 text-xs bg-violet-600 text-white rounded hover:bg-violet-700 disabled:opacity-50"
        >
          {crearMutation.isPending ? "Guardando…" : "Agregar"}
        </button>
      </div>
      {crearMutation.isError && (
        <p className="text-xs text-red-600">Error al crear. Verificá que la materia no esté ya agregada en esta cohorte.</p>
      )}
    </form>
  );
}

export function MateriasDeCarrera({ carrera }: { carrera: Carrera }) {
  const { data: cohortes, isLoading: cohortesLoading } = useCohortes(carrera.id);
  const { data: asignaciones, isLoading: asigLoading } = useAsignaciones({
    carrera_id: carrera.id,
    vigentes_only: true,
  });
  const [asignarCohorteId, setAsignarCohorteId] = useState<string | null>(null);

  const materiasPorCohorte = useMemo(() => {
    const map = new Map<string, Array<{ id: string; nombre: string }>>();
    for (const a of asignaciones ?? []) {
      if (!a.materia_id || !a.cohorte_id || !a.materia_nombre) continue;
      const list = map.get(a.cohorte_id) ?? [];
      if (list.some((m) => m.id === a.materia_id)) continue;
      list.push({ id: a.materia_id, nombre: a.materia_nombre });
      map.set(a.cohorte_id, list);
    }
    return map;
  }, [asignaciones]);

  if (cohortesLoading || asigLoading) {
    return <p className="text-sm text-neutral-400 py-4">Cargando...</p>;
  }

  if (!cohortes || cohortes.length === 0) {
    return <p className="text-sm text-neutral-400 py-4">Esta carrera no tiene cohortes registradas.</p>;
  }

  return (
    <div className="space-y-4 mt-4">
      {cohortes.map((cohorte) => {
        const materias = materiasPorCohorte.get(cohorte.id) ?? [];
        const isAsignando = asignarCohorteId === cohorte.id;
        return (
          <div key={cohorte.id} className="border border-neutral-200 rounded-lg overflow-hidden">
            <div className="bg-neutral-50 px-4 py-2.5 flex items-center gap-3">
              <span className="font-medium text-sm text-neutral-800">{cohorte.nombre}</span>
              <span className="text-xs text-neutral-400">{cohorte.anio}</span>
              <span
                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                  cohorte.estado === "Activa" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-500"
                }`}
              >
                {cohorte.estado}
              </span>
              <button
                onClick={() => setAsignarCohorteId(isAsignando ? null : cohorte.id)}
                className="ml-auto text-xs text-violet-600 hover:underline font-medium"
              >
                {isAsignando ? "Cancelar" : "+ Agregar materia"}
              </button>
            </div>
            {materias.length > 0 ? (
              <ul className="divide-y divide-neutral-100">
                {materias.map((m) => (
                  <li key={m.id} className="px-4 py-2 text-sm text-neutral-700 flex items-center gap-2">
                    <span className="text-neutral-400 text-xs">📖</span>
                    {m.nombre}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="px-4 py-3 text-sm text-neutral-400 italic">Sin materias asignadas.</p>
            )}
            {isAsignando && (
              <AsignarForm
                carreraId={carrera.id}
                cohorteId={cohorte.id}
                onClose={() => setAsignarCohorteId(null)}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
