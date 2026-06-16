/**
 * features/comision/pages/RankingPage.tsx
 *
 * Muestra el ranking de alumnos por actividades aprobadas y nota promedio
 * para una materia/cohorte específica (RN-09).
 *
 * Ruta: /comision/:cohorteId/:materiaId/ranking
 * Permiso requerido: atrasados:ver (guard en router)
 */
import { useParams } from "react-router-dom";
import { useRanking } from "../hooks/useAnalisis";

export function RankingPage() {
  const { cohorteId = "", materiaId = "" } = useParams<{
    cohorteId: string;
    materiaId: string;
  }>();

  const { data, isLoading, isError, error, refetch } = useRanking(
    cohorteId,
    materiaId
  );

  return (
    <div>
      <div className="mb-4">
        <h1 className="text-xl font-bold text-neutral-800">
          Ranking de Alumnos
        </h1>
        <p className="text-sm text-neutral-500 mt-0.5">
          Posicionamiento relativo de los alumnos por actividades aprobadas y
          nota promedio.
        </p>
      </div>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando ranking...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            {error instanceof Error
              ? error.message
              : "Error al cargar el ranking."}
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {data && data.length === 0 && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          No hay alumnos en el ranking para esta materia.
        </div>
      )}

      {data && data.length > 0 && (
        <div className="border border-neutral-200 rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-neutral-50 text-left text-neutral-600">
                <th className="px-4 py-3 font-medium w-16">Posición</th>
                <th className="px-4 py-3 font-medium">Apellido y Nombre</th>
                <th className="px-4 py-3 font-medium text-center">
                  Actividades Aprobadas
                </th>
                <th className="px-4 py-3 font-medium text-center">
                  Promedio
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {data.map((alumno) => (
                <tr
                  key={alumno.entrada_padron_id}
                  className="hover:bg-neutral-50"
                >
                  <td className="px-4 py-3 text-neutral-600">
                    #{alumno.posicion}
                  </td>
                  <td className="px-4 py-3 font-medium text-neutral-800">
                    {alumno.apellidos}, {alumno.nombre}
                  </td>
                  <td className="px-4 py-3 text-center text-neutral-600">
                    {alumno.actividades_aprobadas}
                  </td>
                  <td className="px-4 py-3 text-center text-neutral-600">
                    {alumno.nota_promedio !== null
                      ? alumno.nota_promedio.toFixed(2)
                      : "—"}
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
