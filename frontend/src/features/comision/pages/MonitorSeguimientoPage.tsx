/**
 * features/comision/pages/MonitorSeguimientoPage.tsx
 *
 * FL-02 seguimiento: dashboard de métricas del docente para la comisión.
 * Muestra KPIs globales y la tabla de últimas calificaciones cargadas.
 *
 * Permiso requerido: analisis:ver (guard en router)
 */
import { useParams } from "react-router-dom";
import { useMetricasDocente } from "../hooks/useMetricasDocente";

export function MonitorSeguimientoPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();
  const { data, isLoading, isError, refetch } = useMetricasDocente(materiaId);

  return (
    <div>
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Monitor de Seguimiento
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Actividad reciente e historial de calificaciones cargadas para esta comisión.
      </p>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando métricas...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar las métricas.
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 mb-8">
            <div className="border border-neutral-200 rounded-lg p-4">
              <p className="text-xs text-neutral-500 uppercase tracking-wide font-semibold">
                Importaciones
              </p>
              <p className="mt-1 text-3xl font-bold text-neutral-800">
                {data.total_importaciones}
              </p>
            </div>
            <div className="border border-neutral-200 rounded-lg p-4">
              <p className="text-xs text-neutral-500 uppercase tracking-wide font-semibold">
                Comunicaciones enviadas
              </p>
              <p className="mt-1 text-3xl font-bold text-neutral-800">
                {data.total_comunicaciones_enviadas}
              </p>
            </div>
            <div className="border border-neutral-200 rounded-lg p-4">
              <p className="text-xs text-neutral-500 uppercase tracking-wide font-semibold">
                Última importación
              </p>
              <p className="mt-1 text-sm font-medium text-neutral-700">
                {data.ultima_importacion
                  ? new Date(data.ultima_importacion).toLocaleDateString("es-AR")
                  : "—"}
              </p>
            </div>
          </div>

          <section>
            <h2 className="text-sm font-semibold text-neutral-700 mb-3">
              Últimas calificaciones cargadas
            </h2>

            {data.ultimas_calificaciones.length === 0 ? (
              <p className="text-sm text-neutral-400">
                No hay calificaciones registradas aún.
              </p>
            ) : (
              <div className="border border-neutral-200 rounded-lg overflow-hidden">
                <table className="min-w-full text-sm">
                  <thead>
                    <tr className="bg-neutral-50 border-b border-neutral-200">
                      <th className="px-3 py-2 text-left font-medium text-neutral-700">
                        Alumno
                      </th>
                      <th className="px-3 py-2 text-left font-medium text-neutral-700">
                        Actividad
                      </th>
                      <th className="px-3 py-2 text-right font-medium text-neutral-700">
                        Calificación
                      </th>
                      <th className="px-3 py-2 text-right font-medium text-neutral-700">
                        Fecha
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-100">
                    {data.ultimas_calificaciones.map((cal, idx) => (
                      <tr key={idx} className="hover:bg-neutral-50">
                        <td className="px-3 py-2 text-neutral-800">
                          {cal.alumno_nombre}
                        </td>
                        <td className="px-3 py-2 text-neutral-600">
                          {cal.actividad}
                        </td>
                        <td className="px-3 py-2 text-right font-medium text-neutral-800">
                          {cal.calificacion}
                        </td>
                        <td className="px-3 py-2 text-right text-neutral-500">
                          {new Date(cal.fecha).toLocaleDateString("es-AR")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
