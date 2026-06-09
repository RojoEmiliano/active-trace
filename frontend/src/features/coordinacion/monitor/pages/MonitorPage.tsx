import { useState } from "react";
import { useMonitorCoordinacion } from "../hooks/useMonitor";
import type { MonitorFiltros } from "../types";
import type { AlumnoMonitor } from "../services/monitorService";

export function MonitorPage() {
  const [filtros, setFiltros] = useState<MonitorFiltros>({});
  const { data, isLoading, isError, refetch } = useMonitorCoordinacion(filtros);

  function handleChange(key: keyof MonitorFiltros, value: string) {
    setFiltros((prev) => ({
      ...prev,
      [key]: value || undefined,
    }));
  }

  const alumnos: AlumnoMonitor[] = Array.isArray(data) ? data : [];

  return (
    <div className="max-w-5xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Monitor de alumnos</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Alumnos con atrasos detectados en entregas.
        </p>
      </div>

      <div className="flex flex-wrap gap-3 mb-6">
        <input
          type="text"
          placeholder="Buscar alumno..."
          onChange={(e) => handleChange("busqueda", e.target.value)}
          aria-label="Buscar alumno"
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm w-52"
        />
        <input
          type="date"
          placeholder="Desde"
          onChange={(e) => handleChange("fecha_desde", e.target.value)}
          aria-label="Fecha desde"
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        />
        <input
          type="date"
          placeholder="Hasta"
          onChange={(e) => handleChange("fecha_hasta", e.target.value)}
          aria-label="Fecha hasta"
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        />
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando monitor...</p>
      )}

      {isError && (
        <div className="text-center py-8">
          <p className="text-sm text-red-600 mb-3">Error al cargar los datos del monitor.</p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!isLoading && !isError && alumnos.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          No se encontraron alumnos con atrasos.
        </p>
      )}

      {!isLoading && !isError && alumnos.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Alumno</th>
                <th className="px-4 py-3 text-left font-medium">Cohorte</th>
                <th className="px-4 py-3 text-left font-medium">Entregas faltantes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {alumnos.map((item: AlumnoMonitor, idx: number) => (
                <tr key={idx} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">
                    {item.nombre ?? item.alumno_id}
                  </td>
                  <td className="px-4 py-3 text-neutral-700">
                    {item.cohorte_id ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-red-600 font-medium">
                    {item.entregas_faltantes}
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
