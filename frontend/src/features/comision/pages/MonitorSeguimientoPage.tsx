/**
 * features/comision/pages/MonitorSeguimientoPage.tsx
 *
 * FL-02 seguimiento: estado de actividades por alumno para la comisión.
 *
 * Ruta: /comision/:cohorteId/:materiaId/monitor
 * Permiso requerido: atrasados:ver (guard en router)
 */
import { useParams } from "react-router-dom";
import { useMetricasDocente } from "../hooks/useMetricasDocente";
import type { MonitorEntry } from "../types";
import { BackToHub } from "../components/BackToHub";

export function MonitorSeguimientoPage() {
  const { cohorteId = "", materiaId = "" } = useParams<{
    cohorteId: string;
    materiaId: string;
  }>();

  const { data, isLoading, isError, refetch } = useMetricasDocente(materiaId, cohorteId);

  const alumnos: MonitorEntry[] = Array.isArray(data) ? data : [];

  return (
    <div>
      <BackToHub />
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Monitor de Seguimiento
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Estado de actividades por alumno en esta comisión.
      </p>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando monitor...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar los datos del monitor.
          </p>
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
          No hay alumnos en esta comisión.
        </p>
      )}

      {!isLoading && !isError && alumnos.length > 0 && (
        <div className="border border-neutral-200 rounded-lg overflow-hidden">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="bg-neutral-50 border-b border-neutral-200">
                <th className="px-3 py-2 text-left font-medium text-neutral-700">
                  Alumno
                </th>
                <th className="px-3 py-2 text-right font-medium text-neutral-700">
                  Totales
                </th>
                <th className="px-3 py-2 text-right font-medium text-neutral-700">
                  Aprobadas
                </th>
                <th className="px-3 py-2 text-right font-medium text-neutral-700">
                  Reprobadas
                </th>
                <th className="px-3 py-2 text-right font-medium text-neutral-700">
                  Sin Calificar
                </th>
                <th className="px-3 py-2 text-center font-medium text-neutral-700">
                  Estado
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {alumnos.map((alumno) => (
                <tr key={alumno.entrada_padron_id} className="hover:bg-neutral-50">
                  <td className="px-3 py-2 font-medium text-neutral-800">
                    {alumno.apellidos}, {alumno.nombre}
                  </td>
                  <td className="px-3 py-2 text-right text-neutral-600">
                    {alumno.total_actividades}
                  </td>
                  <td className="px-3 py-2 text-right text-green-600 font-medium">
                    {alumno.aprobadas}
                  </td>
                  <td className="px-3 py-2 text-right text-red-600 font-medium">
                    {alumno.reprobadas}
                  </td>
                  <td className="px-3 py-2 text-right text-neutral-400">
                    {alumno.sin_calificar}
                  </td>
                  <td className="px-3 py-2 text-center">
                    {alumno.atrasado ? (
                      <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-red-100 text-red-700 font-medium">
                        Atrasado
                      </span>
                    ) : (
                      <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-green-100 text-green-700 font-medium">
                        Al día
                      </span>
                    )}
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
