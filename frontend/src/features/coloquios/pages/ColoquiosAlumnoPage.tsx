/**
 * features/coloquios/pages/ColoquiosAlumnoPage.tsx
 *
 * Vista del ALUMNO para ver su reserva activa de coloquio y reservar/cancelar.
 *
 * Ruta: /mis-coloquios
 * Permiso requerido: coloquios:reservar (guard en router)
 *
 * La identidad del alumno se toma exclusivamente de la sesión JWT (regla dura #8).
 */
import { useState } from "react";
import {
  useCancelarReserva,
  useMisReservas,
  useReservarTurno,
} from "../hooks/useColoquiosAlumno";

const RESERVA_ACTIVA_KEY = "Activa";

export function ColoquiosAlumnoPage() {
  const { data: reservas, isLoading, isError, refetch } = useMisReservas();
  const cancelarMutation = useCancelarReserva();
  const reservarMutation = useReservarTurno();

  const [evaluacionId, setEvaluacionId] = useState("");
  const [fechahora, setFechahora] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const reservaActiva = reservas?.find(
    (r) => r.estado === RESERVA_ACTIVA_KEY
  );

  function handleCancelar() {
    if (!reservaActiva) return;
    cancelarMutation.mutate(reservaActiva.id, {
      onError: () => setFormError("Error al cancelar la reserva."),
    });
  }

  function handleReservar(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);

    if (!evaluacionId || !fechahora) {
      setFormError("Todos los campos son obligatorios.");
      return;
    }

    reservarMutation.mutate(
      { evaluacionId, fechaHora: new Date(fechahora).toISOString() },
      {
        onSuccess: () => {
          setEvaluacionId("");
          setFechahora("");
        },
        onError: (err: unknown) => {
          const axiosErr = err as { response?: { status?: number; data?: { detail?: string } } };
          const status = axiosErr?.response?.status;
          const detail = axiosErr?.response?.data?.detail;
          if (status === 409 || detail?.toLowerCase().includes("activa")) {
            setFormError("Ya tenés una reserva activa.");
          } else {
            setFormError(detail ?? "Error al reservar el turno.");
          }
        },
      }
    );
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mis Coloquios</h1>
        <p className="text-sm text-neutral-500 mt-0.5">
          Reservá tu turno de coloquio o gestioná tu reserva activa.
        </p>
      </div>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando reservas...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar tus reservas.
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {/* Reserva activa — card con botón cancelar */}
      {reservaActiva && (
        <div className="border border-blue-200 bg-blue-50 rounded-lg p-5 mb-6">
          <h2 className="text-sm font-semibold text-blue-800 mb-3">
            Reserva Activa
          </h2>
          <dl className="text-sm space-y-2">
            <div className="flex gap-2">
              <dt className="text-blue-600 w-28">Convocatoria:</dt>
              <dd className="text-blue-900 font-mono text-xs break-all">
                {reservaActiva.evaluacion_id}
              </dd>
            </div>
            <div className="flex gap-2">
              <dt className="text-blue-600 w-28">Fecha y hora:</dt>
              <dd className="text-blue-900">
                {new Date(reservaActiva.fecha_hora).toLocaleString("es-AR", {
                  dateStyle: "long",
                  timeStyle: "short",
                })}
              </dd>
            </div>
            <div className="flex gap-2">
              <dt className="text-blue-600 w-28">Estado:</dt>
              <dd className="text-blue-900 font-medium">Activa</dd>
            </div>
          </dl>
          <button
            onClick={handleCancelar}
            disabled={cancelarMutation.isPending}
            className="mt-4 px-4 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 disabled:opacity-50"
          >
            {cancelarMutation.isPending ? "Cancelando..." : "Cancelar Reserva"}
          </button>
        </div>
      )}

      {/* Formulario de reserva (solo si no tiene activa) */}
      {!isLoading && !isError && !reservaActiva && (
        <form
          onSubmit={handleReservar}
          className="border border-neutral-200 rounded-lg p-5 bg-neutral-50"
        >
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">
            Reservar Turno
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">
                ID de la Convocatoria
              </label>
              <input
                type="text"
                value={evaluacionId}
                onChange={(e) => {
                  setEvaluacionId(e.target.value);
                  setFormError(null);
                }}
                placeholder="UUID de la convocatoria..."
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">
                Fecha y hora del turno
              </label>
              <input
                type="datetime-local"
                value={fechahora}
                onChange={(e) => {
                  setFechahora(e.target.value);
                  setFormError(null);
                }}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
            </div>
          </div>
          {formError && (
            <p className="mt-3 text-sm text-red-600">{formError}</p>
          )}
          <button
            type="submit"
            disabled={reservarMutation.isPending}
            className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {reservarMutation.isPending ? "Reservando..." : "Reservar"}
          </button>
        </form>
      )}


    </div>
  );
}
