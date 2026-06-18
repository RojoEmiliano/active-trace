import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useMisAvisos } from "../hooks/useAlumno";
import { postAck } from "@/features/coordinacion/avisos/services/avisosService";
import type { AvisoResponse } from "@/features/coordinacion/avisos/types";

function SeveridadBadge({ severidad }: { severidad: string }) {
  const s = severidad.toLowerCase();
  if (s === "critico") return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">Crítico</span>;
  if (s === "advertencia" || s === "urgente") return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-700">Advertencia</span>;
  return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-700">Info</span>;
}

function AvisoCard({ aviso }: { aviso: AvisoResponse }) {
  const queryClient = useQueryClient();
  const { mutate: confirmar, isPending } = useMutation({
    mutationFn: () => postAck(aviso.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["avisos", "feed"] });
    },
  });

  return (
    <div className="border border-neutral-200 rounded-lg p-4 flex flex-col gap-2">
      <div className="flex items-start gap-2 flex-wrap">
        <SeveridadBadge severidad={aviso.severidad} />
        <span className="font-semibold text-sm text-neutral-800 flex-1">{aviso.titulo}</span>
      </div>
      <p className="text-sm text-neutral-600 leading-relaxed">{aviso.cuerpo}</p>
      {aviso.requiere_ack && (
        <div className="pt-1">
          <button
            onClick={() => confirmar()}
            disabled={isPending}
            className="text-xs px-3 py-1.5 rounded border border-neutral-300 bg-white text-neutral-700 hover:bg-neutral-50 disabled:opacity-50 transition-colors"
          >
            {isPending ? "Confirmando..." : "Confirmar lectura"}
          </button>
        </div>
      )}
    </div>
  );
}

export function MisAvisosPage() {
  const { data, isLoading, isError } = useMisAvisos();

  if (isLoading) {
    return <p className="text-sm text-neutral-400 py-8 text-center">Cargando...</p>;
  }

  if (isError) {
    return <p className="text-sm text-red-500 py-8 text-center">Error al cargar los avisos.</p>;
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mis Avisos</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Comunicados institucionales de tu carrera. Los avisos que requieren confirmación desaparecen tras leerlos.
        </p>
      </div>

      {!data || data.length === 0 ? (
        <div className="border border-neutral-200 rounded-lg px-6 py-10 text-center">
          <p className="text-neutral-500 text-sm">No hay avisos activos por el momento.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {data.map((aviso) => (
            <AvisoCard key={aviso.id} aviso={aviso} />
          ))}
        </div>
      )}
    </div>
  );
}
