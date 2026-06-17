import { useState } from "react";
import { useSession } from "@/features/auth/hooks/useSession";
import { useMaterias, useMisAsignaciones } from "@/shared/hooks";
import { useGuardiasQuery, useCreateGuardia } from "../hooks/useGuardias";

interface CreateForm {
  materia_id: string;
  fecha_hora: string;
  duracion_minutos: string;
  notas: string;
}

const FORM_VACIO: CreateForm = {
  materia_id: "", fecha_hora: "", duracion_minutos: "60", notas: "",
};

export function GuardiasPage() {
  const { permissions } = useSession();
  const puedeRegistrar = permissions.includes("guardias:registrar");
  const puedeVerTodas = permissions.includes("guardias:ver");

  const [filtroMateria, setFiltroMateria] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<CreateForm>(FORM_VACIO);
  const [formError, setFormError] = useState<string | null>(null);

  const { data: todasMaterias } = useMaterias();
  const { data: misAsignaciones } = useMisAsignaciones();

  const misMateriaIds = new Set(
    (misAsignaciones ?? []).map((a) => a.materia_id).filter(Boolean)
  );
  // Formulario: siempre las materias propias del docente
  const materiasFormulario = todasMaterias?.filter((m) => misMateriaIds.has(m.id));
  // Filtro del listado: COORD/ADMIN ven todas, el resto solo las suyas
  const materias = puedeVerTodas ? todasMaterias : materiasFormulario;
  const { data: guardias, isLoading } = useGuardiasQuery(
    filtroMateria ? { materia_id: filtroMateria } : undefined
  );
  const createMutation = useCreateGuardia();

  function materiaNombre(id: string): string {
    return materias?.find((m) => m.id === id)?.nombre ?? id.slice(0, 8) + "…";
  }

  function handleField(
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) {
    setForm((p) => ({ ...p, [e.target.name]: e.target.value }));
    setFormError(null);
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!form.materia_id || !form.fecha_hora || !form.duracion_minutos) {
      setFormError("Materia, fecha/hora y duración son obligatorios.");
      return;
    }
    const duracion = parseInt(form.duracion_minutos, 10);
    if (isNaN(duracion) || duracion < 1) {
      setFormError("La duración debe ser un número entero positivo.");
      return;
    }
    createMutation.mutate(
      {
        materia_id: form.materia_id,
        fecha_hora: new Date(form.fecha_hora).toISOString(),
        duracion_minutos: duracion,
        notas: form.notas || null,
      },
      {
        onSuccess: () => { setForm(FORM_VACIO); setShowForm(false); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setFormError(detail ?? "Error al registrar la guardia.");
        },
      }
    );
  }

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">Guardias</h1>
          <p className="text-sm text-neutral-500 mt-1">
            {puedeVerTodas
              ? "Guardias de atención de todos los docentes del tenant."
              : "Tus guardias de atención a alumnos."}
          </p>
        </div>
        {puedeRegistrar && (
          <button
            onClick={() => { setShowForm((v) => !v); setFormError(null); }}
            className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
          >
            {showForm ? "Cancelar" : "Registrar guardia"}
          </button>
        )}
      </div>

      {/* Formulario de registro */}
      {showForm && puedeRegistrar && (
        <form onSubmit={handleSubmit} className="border border-neutral-200 rounded-lg p-5 mb-5 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nueva guardia</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Materia *</label>
              <select name="materia_id" value={form.materia_id} onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="">Seleccioná una materia</option>
                {materiasFormulario?.map((m) => (
                  <option key={m.id} value={m.id}>{m.nombre}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Duración (minutos) *</label>
              <input name="duracion_minutos" type="number" min="1" value={form.duracion_minutos}
                onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium text-neutral-700 mb-1">Fecha y hora *</label>
              <input name="fecha_hora" type="datetime-local" value={form.fecha_hora}
                onChange={handleField} required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium text-neutral-700 mb-1">Notas</label>
              <textarea name="notas" value={form.notas} onChange={handleField} rows={2}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm resize-none"
                placeholder="Observaciones opcionales..." />
            </div>
          </div>
          {formError && <p className="mt-3 text-sm text-red-600">{formError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? "Registrando..." : "Registrar"}
            </button>
          </div>
        </form>
      )}

      {/* Filtro por materia (visible para COORD/ADMIN) */}
      {puedeVerTodas && (
        <div className="mb-4">
          <select value={filtroMateria} onChange={(e) => setFiltroMateria(e.target.value)}
            className="border border-neutral-300 rounded-lg px-3 py-2 text-sm">
            <option value="">Todas las materias</option>
            {materias?.map((m) => (
              <option key={m.id} value={m.id}>{m.nombre}</option>
            ))}
          </select>
        </div>
      )}

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando guardias...</p>
      )}

      {!isLoading && (guardias ?? []).length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          No hay guardias registradas.
        </p>
      )}

      {!isLoading && (guardias ?? []).length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Materia</th>
                <th className="px-4 py-3 text-left font-medium">Fecha y hora</th>
                <th className="px-4 py-3 text-left font-medium">Duración</th>
                <th className="px-4 py-3 text-left font-medium">Notas</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {guardias!.map((g) => (
                <tr key={g.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">{materiaNombre(g.materia_id)}</td>
                  <td className="px-4 py-3 text-neutral-500">
                    {new Date(g.fecha_hora).toLocaleString("es-AR", {
                      dateStyle: "short",
                      timeStyle: "short",
                    })}
                  </td>
                  <td className="px-4 py-3 text-neutral-500">{g.duracion_minutos} min</td>
                  <td className="px-4 py-3 text-neutral-500">{g.notas ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
