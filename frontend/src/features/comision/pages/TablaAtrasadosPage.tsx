/**
 * features/comision/pages/TablaAtrasadosPage.tsx
 *
 * FL-02 paso 5: lista de alumnos con entregas faltantes / nota bajo umbral.
 *
 * Ruta: /comision/:cohorteId/:materiaId/atrasados
 * Permiso requerido: atrasados:ver (guard en router)
 */
import { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { BackToHub } from "../components/BackToHub";
import { AlumnoTable } from "../components/AlumnoTable";
import { useAtrasados } from "../hooks/useAtrasados";
import { useSession } from "@/features/auth/hooks/useSession";

export function TablaAtrasadosPage() {
  const { cohorteId = "", materiaId = "" } = useParams<{
    cohorteId: string;
    materiaId: string;
  }>();
  const navigate = useNavigate();
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const { permissions } = useSession();
  const puedeComunicar = permissions.includes("comunicacion:enviar");

  const { data, isLoading, isError, refetch } = useAtrasados(materiaId, cohorteId);

  function handleComunicar() {
    void navigate(`/comision/${materiaId}/comunicar`, {
      state: { alumnoIds: selectedIds },
    });
  }

  return (
    <div>
      <BackToHub />
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">
            Alumnos Atrasados
          </h1>
          <p className="text-sm text-neutral-500 mt-0.5">
            Alumnos con entregas faltantes o nota bajo el umbral configurado.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to={`/comision/${cohorteId}/${materiaId}/ranking`}
            className="px-3 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50"
          >
            Ranking
          </Link>
          <Link
            to={`/comision/${cohorteId}/${materiaId}/notas-finales`}
            className="px-3 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50"
          >
            Notas Finales
          </Link>
          {puedeComunicar && selectedIds.length > 0 && (
            <button
              onClick={handleComunicar}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
            >
              Comunicar ({selectedIds.length})
            </button>
          )}
        </div>
      </div>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar los datos.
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
        <div className="border border-neutral-200 rounded-lg overflow-hidden">
          <AlumnoTable
            alumnos={data}
            selectedIds={selectedIds}
            onSelectionChange={setSelectedIds}
            selectable={puedeComunicar}
          />
        </div>
      )}
    </div>
  );
}
