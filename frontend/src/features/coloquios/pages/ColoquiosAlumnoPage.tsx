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
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  useCancelarReserva,
  useMisReservas,
  useReservarTurno,
} from "../hooks/useColoquiosAlumno";
import { useConvocatorias } from "../../coordinacion/coloquios/hooks/useColoquios";

const reservaSchema = z.object({
  evaluacion_id: z.string().uuid("Seleccionar una convocatoria"),
  fechahora: z.string().min(1, "Fecha requerida"),
});

type ReservaForm = z.infer<typeof reservaSchema>;

const RESERVA_ACTIVA_KEY = "Activa";

export function ColoquiosAlumnoPage() {
  const { data: reservas, isLoading, isError, refetch } = useMisReservas();
  const { data: convocatorias = [], isLoading: loadingConvocatorias } =
    useConvocatorias();
  const cancelarMutation = useCancelarReserva();
  const reservarMutation = useReservarTurno();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ReservaForm>({
    resolver: zodResolver(reservaSchema),
  });

  const reservaActiva = reservas?.find((r) => r.estado === RESERVA_ACTIVA_KEY);

  function handleCancelar() {
    if (!reservaActiva) return;
    cancelarMutation.mutate(reservaActiva.id);
  }

  function onSubmit(values: ReservaForm) {
    reservarMutation.mutate(
      {
        evaluacionId: values.evaluacion_id,
        fechaHora: new Date(values.fechahora).toISOString(),
      },
      {
        onSuccess: () => reset(),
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
          <p className="text-sm text-red-600 mb-3">Error al cargar tus reservas.</p>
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
          onSubmit={(e) => void handleSubmit(onSubmit)(e)}
          noValidate
          className="border border-neutral-200 rounded-lg p-5 bg-neutral-50"
        >
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">
            Reservar Turno
          </h2>

          {loadingConvocatorias && (
            <p className="text-sm text-neutral-400">Cargando convocatorias...</p>
          )}

          {!loadingConvocatorias && convocatorias.length === 0 && (
            <p className="text-sm text-neutral-500 py-2">
              No hay convocatorias disponibles en este momento.
            </p>
          )}

          {!loadingConvocatorias && convocatorias.length > 0 && (
            <div className="space-y-4">
              <div>
                <label
                  htmlFor="evaluacion_id"
                  className="block text-sm font-medium text-neutral-700 mb-1"
                >
                  Convocatoria
                </label>
                <select
                  id="evaluacion_id"
                  {...register("evaluacion_id")}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                >
                  <option value="">Seleccioná una convocatoria</option>
                  {convocatorias.map((conv) => (
                    <option key={conv.id} value={conv.id}>
                      {conv.instancia} — {conv.cupos_libres} cupo
                      {conv.cupos_libres !== 1 ? "s" : ""} disponible
                      {conv.cupos_libres !== 1 ? "s" : ""}
                    </option>
                  ))}
                </select>
                {errors.evaluacion_id && (
                  <p className="mt-1 text-xs text-red-600">
                    {errors.evaluacion_id.message}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="fechahora"
                  className="block text-sm font-medium text-neutral-700 mb-1"
                >
                  Fecha y hora del turno
                </label>
                <input
                  id="fechahora"
                  type="datetime-local"
                  {...register("fechahora")}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                />
                {errors.fechahora && (
                  <p className="mt-1 text-xs text-red-600">
                    {errors.fechahora.message}
                  </p>
                )}
              </div>
            </div>
          )}

          {reservarMutation.isError && (
            <p className="mt-3 text-sm text-red-600">
              {(() => {
                const err = reservarMutation.error as {
                  response?: { status?: number; data?: { detail?: string } };
                };
                const status = err?.response?.status;
                const detail = err?.response?.data?.detail;
                if (status === 409 || detail?.toLowerCase().includes("activa")) {
                  return "Ya tenés una reserva activa.";
                }
                return detail ?? "Error al reservar el turno.";
              })()}
            </p>
          )}

          <button
            type="submit"
            disabled={reservarMutation.isPending || convocatorias.length === 0}
            className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {reservarMutation.isPending ? "Reservando..." : "Reservar"}
          </button>
        </form>
      )}
    </div>
  );
}
