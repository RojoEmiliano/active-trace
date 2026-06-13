import { useState } from "react";
import { useMisAsignaciones } from "../hooks/useEquipos";
import type { AsignacionRead } from "../types";

export function MisEquiposPage() {
  const { data, isLoading, isError, refetch } = useMisAsignaciones();
  const [vigentesOnly, setVigentesOnly] = useState(false);

  const asignaciones: AsignacionRead[] = data ?? [];
  const filtradas = vigentesOnly
    ? asignaciones.filter((a) => a.estado_vigencia === "vigente")
    : asignaciones;

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">Mis Asignaciones</h1>
          <p className="text-sm text-neutral-500 mt-1">
            Materias y roles asignados a tu usuario.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-neutral-600 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={vigentesOnly}
            onChange={(e) => setVigentesOnly(e.target.checked)}
            className="rounded border-neutral-300"
          />
          Solo vigentes
        </label>
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando...</p>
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
          {vigentesOnly ? "No tenés asignaciones vigentes." : "No tenés asignaciones."}
        </p>
      )}

      {!isLoading && !isError && filtradas.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Materia</th>
                <th className="px-4 py-3 text-left font-medium">Rol</th>
                <th className="px-4 py-3 text-left font-medium">Desde</th>
                <th className="px-4 py-3 text-left font-medium">Hasta</th>
                <th className="px-4 py-3 text-left font-medium">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {filtradas.map((a) => (
                <tr key={a.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">{a.materia_nombre ?? "—"}</td>
                  <td className="px-4 py-3 text-neutral-700">{a.rol_nombre}</td>
                  <td className="px-4 py-3 text-neutral-500">{a.desde}</td>
                  <td className="px-4 py-3 text-neutral-500">{a.hasta ?? "Sin vencimiento"}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      a.estado_vigencia === "vigente"
                        ? "bg-green-100 text-green-700"
                        : a.estado_vigencia === "futura"
                        ? "bg-blue-100 text-blue-700"
                        : "bg-neutral-100 text-neutral-600"
                    }`}>
                      {a.estado_vigencia}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
