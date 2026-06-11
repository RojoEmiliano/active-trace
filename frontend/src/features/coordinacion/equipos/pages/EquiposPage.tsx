import { useState } from "react";
import { Link } from "react-router-dom";
import { useAsignaciones } from "../hooks/useEquipos";
import type { AsignacionRead } from "../types";

export function EquiposPage() {
  const { data, isLoading, isError, refetch } = useAsignaciones();
  const [filtroEstado, setFiltroEstado] = useState("");

  const asignaciones: AsignacionRead[] = data ?? [];
  const filtradas = filtroEstado
    ? asignaciones.filter((a) => a.estado_vigencia === filtroEstado)
    : asignaciones;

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
          <Link
            to="/coordinacion/equipos/masiva"
            className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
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
                <th className="px-4 py-3 text-left font-medium">Materia</th>
                <th className="px-4 py-3 text-left font-medium">Vigencia</th>
                <th className="px-4 py-3 text-left font-medium">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {filtradas.map((a) => (
                <tr key={a.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">
                    {a.usuario_apellidos}, {a.usuario_nombre}
                  </td>
                  <td className="px-4 py-3 text-neutral-700">{a.rol_nombre}</td>
                  <td className="px-4 py-3 text-neutral-700">{a.materia_nombre ?? "—"}</td>
                  <td className="px-4 py-3 text-neutral-500">
                    {a.desde} — {a.hasta ?? "sin vencimiento"}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      a.estado_vigencia === "vigente"
                        ? "bg-green-100 text-green-700"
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
