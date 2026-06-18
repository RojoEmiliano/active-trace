/**
 * features/comision/pages/ComisionHubPage.tsx
 *
 * Hub de navegación por comisión. Lista las asignaciones vigentes del usuario
 * que tienen materia_id y ofrece acceso a cada módulo de comisión.
 *
 * Ruta: /comision
 * Permiso: atrasados:ver
 */
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useMisAsignaciones } from "@/features/coordinacion/equipos/hooks/useEquipos";
import { useMaterias } from "@/shared/hooks";
import { useSession } from "@/features/auth/hooks/useSession";

interface Comision {
  materia_id: string;
  cohorte_id: string | null;
  materia_nombre: string;
}

export function ComisionHubPage() {
  const { permissions } = useSession();
  const puedeImportar = permissions.includes("calificaciones:importar");
  const puedeComunicar = permissions.includes("comunicacion:enviar");

  const { data: asignaciones, isLoading, isError, refetch } = useMisAsignaciones();
  const { data: materias = [] } = useMaterias();

  const materiaMap = useMemo(() => {
    const map: Record<string, string> = {};
    for (const m of materias) {
      map[m.id] = m.nombre;
    }
    return map;
  }, [materias]);

  const comisiones = useMemo((): Comision[] => {
    const seen = new Set<string>();
    const result: Comision[] = [];
    for (const a of asignaciones ?? []) {
      if (!a.materia_id || a.estado_vigencia !== "vigente") continue;
      const key = `${a.materia_id}:${a.cohorte_id ?? ""}`;
      if (!seen.has(key)) {
        seen.add(key);
        result.push({
          materia_id: a.materia_id,
          cohorte_id: a.cohorte_id,
          materia_nombre: materiaMap[a.materia_id] ?? `Materia ${a.materia_id.slice(0, 8)}`,
        });
      }
    }
    return result;
  }, [asignaciones, materiaMap]);

  return (
    <div className="max-w-4xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mis Comisiones</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Módulos disponibles para cada materia asignada vigente.
        </p>
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando comisiones...</p>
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

      {!isLoading && !isError && comisiones.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          No tenés comisiones vigentes asignadas con materia.
        </p>
      )}

      <div className="space-y-4">
        {comisiones.map(({ materia_id, cohorte_id, materia_nombre }) => (
          <div
            key={`${materia_id}:${cohorte_id ?? ""}`}
            className="border border-neutral-200 rounded-lg p-5"
          >
            <h2 className="text-base font-semibold text-neutral-800 mb-3">
              {materia_nombre}
            </h2>
            <div className="flex flex-wrap gap-2">
              {puedeImportar && (
                <Link
                  to={`/comision/${materia_id}/importar`}
                  className="px-3 py-1.5 bg-blue-600 text-white rounded text-sm font-medium hover:bg-blue-700"
                >
                  Importar calificaciones
                </Link>
              )}
              {puedeComunicar && (
                <Link
                  to={`/comision/${materia_id}/comunicar`}
                  className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
                >
                  Comunicar atrasos
                </Link>
              )}
              {puedeImportar && (
                <Link
                  to={`/comision/${materia_id}/umbral`}
                  className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
                >
                  Config. umbral
                </Link>
              )}
              {cohorte_id && (
                <>
                  <Link
                    to={`/comision/${cohorte_id}/${materia_id}/atrasados`}
                    className="px-3 py-1.5 bg-orange-600 text-white rounded text-sm font-medium hover:bg-orange-700"
                  >
                    Alumnos atrasados
                  </Link>
                  <Link
                    to={`/comision/${cohorte_id}/${materia_id}/monitor`}
                    className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
                  >
                    Monitor
                  </Link>
                  <Link
                    to={`/comision/${cohorte_id}/${materia_id}/ranking`}
                    className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
                  >
                    Ranking
                  </Link>
                  <Link
                    to={`/comision/${cohorte_id}/${materia_id}/notas-finales`}
                    className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
                  >
                    Notas finales
                  </Link>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
