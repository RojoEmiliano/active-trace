import { useMemo, useState } from "react";
import { useMonitorCoordinacion } from "../hooks/useMonitor";
import type { AlumnoMonitor } from "../services/monitorService";
import { useMisAsignaciones } from "@/features/coordinacion/equipos/hooks/useEquipos";
import { useMaterias } from "@/shared/hooks";

export function MonitorPage() {
  const {
    data: asignaciones = [],
    isLoading: cargandoAsignaciones,
    isError: fallaronAsignaciones,
    refetch: recargarAsignaciones,
  } = useMisAsignaciones();
  const { data: materias = [] } = useMaterias();

  const materiaMap = useMemo(() => {
    const m: Record<string, string> = {};
    for (const mat of materias) m[mat.id] = mat.nombre;
    return m;
  }, [materias]);

  const opcionesComision = useMemo(() => {
    const seen = new Set<string>();
    const result: { materia_id: string; cohorte_id: string; label: string }[] = [];
    for (const a of asignaciones) {
      if (!a.materia_id || !a.cohorte_id || a.estado_vigencia !== "vigente") continue;
      const key = `${a.materia_id}:${a.cohorte_id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      result.push({
        materia_id: a.materia_id,
        cohorte_id: a.cohorte_id,
        label: materiaMap[a.materia_id] ?? a.materia_id.slice(0, 8),
      });
    }
    return result;
  }, [asignaciones, materiaMap]);

  const [seleccionIdx, setSeleccionIdx] = useState(0);
  const [busqueda, setBusqueda] = useState("");

  const seleccion = opcionesComision[seleccionIdx] ?? null;

  const filtros = seleccion
    ? { materia_id: seleccion.materia_id, cohorte_id: seleccion.cohorte_id, busqueda: busqueda || undefined }
    : {};

  const { data, isLoading, isError, refetch } = useMonitorCoordinacion(filtros);

  const alumnos: AlumnoMonitor[] = Array.isArray(data) ? data : [];

  const alumnosFiltrados = busqueda
    ? alumnos.filter((a) =>
        `${a.nombre} ${a.apellidos}`.toLowerCase().includes(busqueda.toLowerCase())
      )
    : alumnos;

  return (
    <div className="max-w-5xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Monitor de alumnos</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Alumnos con atrasos detectados en entregas.
        </p>
      </div>

      {cargandoAsignaciones && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando monitor...</p>
      )}

      {fallaronAsignaciones && (
        <div className="text-center py-8">
          <p className="text-sm text-red-600 mb-3">Error al cargar tus comisiones.</p>
          <button
            onClick={() => void recargarAsignaciones()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!cargandoAsignaciones && !fallaronAsignaciones && opcionesComision.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          No tenés comisiones vigentes asignadas para monitorear.
        </p>
      )}

      {opcionesComision.length > 0 && (
        <>
          <div className="flex flex-wrap gap-3 mb-6">
            {opcionesComision.length > 1 && (
              <select
                value={seleccionIdx}
                onChange={(e) => setSeleccionIdx(Number(e.target.value))}
                className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                aria-label="Seleccionar materia"
              >
                {opcionesComision.map((op, i) => (
                  <option key={op.materia_id} value={i}>{op.label}</option>
                ))}
              </select>
            )}
            <input
              type="text"
              placeholder="Buscar alumno..."
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              aria-label="Buscar alumno"
              className="border border-neutral-300 rounded-lg px-3 py-2 text-sm w-52"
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

          {!isLoading && !isError && alumnosFiltrados.length === 0 && (
            <p className="text-sm text-neutral-400 py-8 text-center">
              No se encontraron alumnos con atrasos.
            </p>
          )}

          {!isLoading && !isError && alumnosFiltrados.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-neutral-200">
              <table className="w-full text-sm">
                <thead className="bg-neutral-50 text-neutral-600">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium">Alumno</th>
                    <th className="px-4 py-3 text-left font-medium">Motivo</th>
                    <th className="px-4 py-3 text-left font-medium">Actividades con issues</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {alumnosFiltrados.map((item) => {
                    const issues = [
                      ...item.actividades_insuficientes.map((a) => `⚠️ ${a}`),
                      ...item.actividades_faltantes.map((a) => `❌ ${a}`),
                    ].join(", ");
                    return (
                      <tr key={item.entrada_padron_id} className="hover:bg-neutral-50">
                        <td className="px-4 py-3 text-neutral-700 font-medium">
                          {item.nombre} {item.apellidos}
                        </td>
                        <td className="px-4 py-3 text-neutral-500">
                          {item.motivo.replace(/_/g, " ")}
                        </td>
                        <td className="px-4 py-3 text-red-600">
                          {issues || "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
