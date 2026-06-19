import { useState, useMemo, useEffect } from "react";
import { Link } from "react-router-dom";
import { useAsignaciones, useRoles, useCrearAsignacion } from "../hooks/useEquipos";
import { useCohortes, useMaterias } from "@/shared/hooks";
import type { AsignacionRead } from "../types";

const ROLES_EXCLUIDOS = ["ALUMNO"];

interface NuevaAsignForm {
  usuario_id: string;
  rol_id: string;
  desde: string;
  hasta: string;
  cohorte_id: string;
  materia_id: string;
  carrera_id: string;
}

const FORM_VACIO: NuevaAsignForm = {
  usuario_id: "", rol_id: "", desde: new Date().toISOString().slice(0, 10),
  hasta: "", cohorte_id: "", materia_id: "", carrera_id: "",
};

export function EquiposPage() {
  const { data, isLoading, isError, refetch } = useAsignaciones();
  const [filtroEstado, setFiltroEstado] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<NuevaAsignForm>(FORM_VACIO);
  const [formError, setFormError] = useState<string | null>(null);

  const { data: roles } = useRoles();
  const { data: cohortes } = useCohortes();
  const { data: materias } = useMaterias();
  const crearMutation = useCrearAsignacion();

  const asignaciones: AsignacionRead[] = data ?? [];
  const filtradas = filtroEstado
    ? asignaciones.filter((a) => a.estado_vigencia === filtroEstado)
    : asignaciones;

  // Docentes y administrativos: usuarios con rol no-ALUMNO, con sus roles listados
  const docentesYAdmin = useMemo(() => {
    const seen = new Map<string, { id: string; nombre: string; apellidos: string; roles: string[] }>();
    for (const a of asignaciones) {
      if (!a.usuario_id || !a.rol_nombre) continue;
      if (ROLES_EXCLUIDOS.includes(a.rol_nombre.toUpperCase())) continue;
      const entry = seen.get(a.usuario_id);
      if (entry) {
        if (!entry.roles.includes(a.rol_nombre)) entry.roles.push(a.rol_nombre);
      } else {
        seen.set(a.usuario_id, {
          id: a.usuario_id,
          nombre: a.usuario_nombre ?? "",
          apellidos: a.usuario_apellidos ?? "",
          roles: [a.rol_nombre],
        });
      }
    }
    return Array.from(seen.values()).sort((a, b) => a.apellidos.localeCompare(b.apellidos));
  }, [asignaciones]);

  // Cascading filter: materia ↔ cohorte via asignaciones existentes
  const cohortesPermitidas = useMemo<Set<string> | null>(() => {
    if (!form.materia_id) return null;
    return new Set(
      asignaciones
        .filter(a => a.materia_id === form.materia_id && a.cohorte_id)
        .map(a => a.cohorte_id as string)
    );
  }, [asignaciones, form.materia_id]);

  const materiasPermitidas = useMemo<Set<string> | null>(() => {
    if (!form.cohorte_id) return null;
    return new Set(
      asignaciones
        .filter(a => a.cohorte_id === form.cohorte_id && a.materia_id)
        .map(a => a.materia_id as string)
    );
  }, [asignaciones, form.cohorte_id]);

  // Auto-limpiar selección inválida al cambiar el otro filtro
  useEffect(() => {
    if (form.materia_id && materiasPermitidas && !materiasPermitidas.has(form.materia_id)) {
      setForm(p => ({ ...p, materia_id: "" }));
    }
  }, [materiasPermitidas, form.materia_id]);

  useEffect(() => {
    if (form.cohorte_id && cohortesPermitidas && !cohortesPermitidas.has(form.cohorte_id)) {
      setForm(p => ({ ...p, cohorte_id: "" }));
    }
  }, [cohortesPermitidas, form.cohorte_id]);

  const materiasFiltradas = materias?.filter(m => !materiasPermitidas || materiasPermitidas.has(m.id)) ?? [];
  const cohortesFiltradas = cohortes?.filter(c => !cohortesPermitidas || cohortesPermitidas.has(c.id)) ?? [];

  function handleField(e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) {
    const { name, value } = e.target;
    setForm((p) => ({ ...p, [name]: value }));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!form.usuario_id || !form.rol_id || !form.desde) {
      setFormError("Docente, rol y fecha de inicio son obligatorios.");
      return;
    }
    crearMutation.mutate(
      {
        usuario_id: form.usuario_id,
        rol_id: form.rol_id,
        desde: form.desde,
        ...(form.hasta ? { hasta: form.hasta } : {}),
        ...(form.cohorte_id ? { cohorte_id: form.cohorte_id } : {}),
        ...(form.materia_id ? { materia_id: form.materia_id } : {}),
        ...(form.carrera_id ? { carrera_id: form.carrera_id } : {}),
      },
      {
        onSuccess: () => { setForm(FORM_VACIO); setShowForm(false); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setFormError(detail ?? "No se pudo crear la asignación.");
        },
      }
    );
  }

  return (
    <div className="max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">Equipos Docentes</h1>
          <p className="text-sm text-neutral-500 mt-1">
            Gestión de asignaciones del tenant.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => { setShowForm((v) => !v); setFormError(null); }}
            className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
          >
            {showForm ? "Cancelar" : "Nueva asignación"}
          </button>
          <Link
            to="/coordinacion/equipos/masiva"
            className="px-3 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50"
          >
            Asignación masiva
          </Link>
          <Link
            to="/coordinacion/equipos/clonar"
            className="px-3 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50"
          >
            Clonar equipo
          </Link>
        </div>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nueva asignación</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Docente *</label>
              <select name="usuario_id" value={form.usuario_id} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná un docente</option>
                {docentesYAdmin.map((u) => (
                  <option key={u.id} value={u.id}>
                    {[u.apellidos, u.nombre].filter(Boolean).join(", ")}
                    {u.roles.length > 0 ? ` · ${u.roles.join(" / ")}` : ""}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Rol *</label>
              <select name="rol_id" value={form.rol_id} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná un rol</option>
                {roles?.map((r) => (
                  <option key={r.id} value={r.id}>{r.nombre}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Desde *</label>
              <input name="desde" type="date" value={form.desde} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Hasta (opcional)</label>
              <input name="hasta" type="date" value={form.hasta} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">
                Materia <span className="text-neutral-400 font-normal">(opcional)</span>
              </label>
              <select name="materia_id" value={form.materia_id} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Sin materia</option>
                {materiasFiltradas.map((m) => (
                  <option key={m.id} value={m.id}>{m.nombre}</option>
                ))}
              </select>
              {materiasPermitidas !== null && (
                <p className="text-xs text-neutral-400 mt-1">
                  {materiasFiltradas.length} disponible{materiasFiltradas.length !== 1 ? "s" : ""}
                </p>
              )}
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">
                Cohorte <span className="text-neutral-400 font-normal">(opcional)</span>
              </label>
              <select name="cohorte_id" value={form.cohorte_id} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Sin cohorte</option>
                {cohortesFiltradas.map((c) => (
                  <option key={c.id} value={c.id}>{c.nombre}</option>
                ))}
              </select>
              {cohortesPermitidas !== null && (
                <p className="text-xs text-neutral-400 mt-1">
                  {cohortesFiltradas.length} disponible{cohortesFiltradas.length !== 1 ? "s" : ""}
                </p>
              )}
            </div>
          </div>
          {formError && <p className="mt-3 text-sm text-red-600">{formError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={crearMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {crearMutation.isPending ? "Guardando..." : "Crear asignación"}
            </button>
          </div>
        </form>
      )}

      <div className="mb-4">
        <select
          value={filtroEstado}
          onChange={(e) => setFiltroEstado(e.target.value)}
          aria-label="Filtrar por estado"
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        >
          <option value="">Todos los estados</option>
          <option value="vigente">Vigente</option>
          <option value="vencida">Vencida</option>
          <option value="futura">Futura</option>
        </select>
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando asignaciones...</p>
      )}

      {isError && (
        <div className="text-center py-8">
          <p className="text-sm text-red-600 mb-3">Error al cargar las asignaciones.</p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!isLoading && !isError && filtradas.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          No hay asignaciones activas.
        </p>
      )}

      {!isLoading && !isError && filtradas.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Docente</th>
                <th className="px-4 py-3 text-left font-medium">Rol</th>
                <th className="px-4 py-3 text-left font-medium">Materias</th>
                <th className="px-4 py-3 text-left font-medium">Vigencia</th>
                <th className="px-4 py-3 text-left font-medium">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {(() => {
                const grupos = new Map<string, { rep: AsignacionRead; materias: string[] }>();
                for (const a of filtradas) {
                  const key = `${a.usuario_id}|${a.rol_id}|${a.cohorte_id ?? ""}|${a.desde}|${a.hasta ?? ""}`;
                  const g = grupos.get(key);
                  if (g) {
                    if (a.materia_nombre && !g.materias.includes(a.materia_nombre)) {
                      g.materias.push(a.materia_nombre);
                    }
                  } else {
                    grupos.set(key, { rep: a, materias: a.materia_nombre ? [a.materia_nombre] : [] });
                  }
                }
                return Array.from(grupos.values()).map(({ rep, materias }) => (
                  <tr key={rep.id} className="hover:bg-neutral-50">
                    <td className="px-4 py-3 text-neutral-700">
                      {rep.usuario_apellidos}, {rep.usuario_nombre}
                    </td>
                    <td className="px-4 py-3 text-neutral-700">{rep.rol_nombre}</td>
                    <td className="px-4 py-3 text-neutral-700">
                      {materias.length > 0 ? materias.join(", ") : "—"}
                    </td>
                    <td className="px-4 py-3 text-neutral-500">
                      {rep.desde} — {rep.hasta ?? "sin vencimiento"}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                        rep.estado_vigencia === "vigente"
                          ? "bg-green-100 text-green-700"
                          : "bg-neutral-100 text-neutral-600"
                      }`}>
                        {rep.estado_vigencia}
                      </span>
                    </td>
                  </tr>
                ));
              })()}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
