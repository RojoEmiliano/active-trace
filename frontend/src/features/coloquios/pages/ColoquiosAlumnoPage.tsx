/**
 * features/coloquios/pages/ColoquiosAlumnoPage.tsx
 *
 * Vista del ALUMNO para gestionar sus reservas de coloquio.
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
  useConvocatoriasAlumno,
  useMisReservas,
  useReservarTurno,
} from "../hooks/useColoquiosAlumno";
import type { ReservaAlumno } from "../types";
import type { ConvocatoriaOut } from "@/features/coordinacion/coloquios/types";

// Los coloquios se guardan como día elegido a las 00:00 UTC: se muestran en UTC
// para que en Argentina (UTC-3) no aparezca el día anterior.

const reservaSchema = z.object({
  evaluacion_id: z.string().uuid("Seleccionar una convocatoria"),
});

type ReservaForm = z.infer<typeof reservaSchema>;

function ReservaCard({
  reserva,
  convocatoria,
  onCancelar,
  canceling,
}: {
  reserva: ReservaAlumno;
  convocatoria: ConvocatoriaOut | undefined;
  onCancelar: () => void;
  canceling: boolean;
}) {
  return (
    <div className="border border-blue-200 bg-blue-50 rounded-lg p-5">
      <h2 className="text-sm font-semibold text-blue-800 mb-3">Reserva Activa</h2>
      <dl className="text-sm space-y-2">
        <div className="flex gap-2">
          <dt className="text-blue-600 w-28 shrink-0">Instancia:</dt>
          <dd className="text-blue-900 font-medium">
            {convocatoria?.instancia ?? "—"}
          </dd>
        </div>
        <div className="flex gap-2">
          <dt className="text-blue-600 w-28 shrink-0">Fecha y hora:</dt>
          <dd className="text-blue-900">
            {new Date(reserva.fecha_hora).toLocaleString("es-AR", {
              dateStyle: "long",
              timeStyle: "short",
              timeZone: "UTC",
            })}
          </dd>
        </div>
        {convocatoria && (
          <div className="flex gap-2">
            <dt className="text-blue-600 w-28 shrink-0">Cupos libres:</dt>
            <dd className="text-blue-900">{convocatoria.cupos_libres}</dd>
          </div>
        )}
        <div className="flex gap-2">
          <dt className="text-blue-600 w-28 shrink-0">Estado:</dt>
          <dd className="text-blue-900 font-medium">Activa</dd>
        </div>
      </dl>
      <button
        onClick={onCancelar}
        disabled={canceling}
        className="mt-4 px-4 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 disabled:opacity-50"
      >
        {canceling ? "Cancelando..." : "Cancelar Reserva"}
      </button>
    </div>
  );
}

export function ColoquiosAlumnoPage() {
  const {
    data: reservas = [],
    isLoading,
    isError: fallaronReservas,
    refetch: recargarReservas,
  } = useMisReservas();
  const {
    data: convocatorias = [],
    isLoading: loadingConvocatorias,
    isError: fallaronConvocatorias,
    refetch: recargarConvocatorias,
  } = useConvocatoriasAlumno();
  const isError = fallaronReservas || fallaronConvocatorias;
  const cancelarMutation = useCancelarReserva();
  const reservarMutation = useReservarTurno();

  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors },
  } = useForm<ReservaForm>({
    resolver: zodResolver(reservaSchema),
  });

  const ambosListos = !isLoading && !loadingConvocatorias;
  const reservasActivas = reservas.filter((r) => r.estado === "Activa");
  const reservadasIds = new Set(reservasActivas.map((r) => r.evaluacion_id));
  const convocatoriasDisponibles = ambosListos
    ? convocatorias.filter((c) => !reservadasIds.has(c.id))
    : [];

  const selectedId = watch("evaluacion_id");
  const convSeleccionada = convocatorias.find((c) => c.id === selectedId);

  function onSubmit(values: ReservaForm) {
    const conv = convocatorias.find((c) => c.id === values.evaluacion_id);
    if (!conv) return;
    reservarMutation.mutate(
      {
        evaluacionId: values.evaluacion_id,
        fechaHora: conv.fecha_inicio,
      },
      {
        onSuccess: () => reset(),
      }
    );
  }

  const convLookup = Object.fromEntries(convocatorias.map((c) => [c.id, c]));

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mis Coloquios</h1>
        <p className="text-sm text-neutral-500 mt-0.5">
          Reservá tu turno de coloquio o gestioná tus reservas activas.
        </p>
      </div>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando reservas...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">Error al cargar tus coloquios.</p>
          <button
            onClick={() => {
              if (fallaronReservas) void recargarReservas();
              if (fallaronConvocatorias) void recargarConvocatorias();
            }}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {/* Reservas activas — una card por cada una */}
      {!isLoading && reservasActivas.length > 0 && (
        <div className="space-y-4 mb-6">
          {reservasActivas.map((r) => (
            <ReservaCard
              key={r.id}
              reserva={r}
              convocatoria={convLookup[r.evaluacion_id]}
              onCancelar={() => cancelarMutation.mutate(r.id)}
              canceling={cancelarMutation.isPending}
            />
          ))}
        </div>
      )}

      {/* Formulario de reserva — visible si hay convocatorias que aún no reservó */}
      {!isLoading && !isError && (
        <form
          onSubmit={(e) => void handleSubmit(onSubmit)(e)}
          noValidate
          className="border border-neutral-200 rounded-lg p-5 bg-neutral-50"
        >
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">
            Reservar Turno
          </h2>

          {!ambosListos && (
            <p className="text-sm text-neutral-400">Cargando convocatorias...</p>
          )}

          {ambosListos && convocatoriasDisponibles.length === 0 && (
            <p className="text-sm text-neutral-500 py-2">
              {convocatorias.length === 0
                ? "No hay convocatorias disponibles en este momento."
                : "Ya tenés una reserva activa en todas tus convocatorias disponibles."}
            </p>
          )}

          {ambosListos && convocatoriasDisponibles.length > 0 && (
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
                  {convocatoriasDisponibles.map((conv) => (
                    <option key={conv.id} value={conv.id}>
                      {conv.instancia} —{" "}
                      {new Date(conv.fecha_inicio).toLocaleDateString("es-AR", {
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                        timeZone: "UTC",
                      })}{" "}
                      — {conv.cupos_libres} cupo
                      {conv.cupos_libres !== 1 ? "s" : ""} libre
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

              {/* Fecha fija de la convocatoria — solo informativa, no editable */}
              {convSeleccionada && (
                <div className="rounded-lg bg-white border border-neutral-200 px-4 py-3 text-sm">
                  <span className="text-neutral-500">Fecha del coloquio: </span>
                  <span className="font-medium text-neutral-800">
                    {new Date(convSeleccionada.fecha_inicio).toLocaleString("es-AR", {
                      dateStyle: "long",
                      timeStyle: "short",
              timeZone: "UTC",
                    })}
                  </span>
                </div>
              )}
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
                if (status === 409 && detail?.toLowerCase().includes("activa")) {
                  return "Ya tenés una reserva activa en esta convocatoria.";
                }
                if (status === 403) {
                  return detail ?? "No estás habilitado para esta convocatoria.";
                }
                return detail ?? "Error al reservar el turno.";
              })()}
            </p>
          )}

          {ambosListos && convocatoriasDisponibles.length > 0 && (
            <button
              type="submit"
              disabled={reservarMutation.isPending}
              className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {reservarMutation.isPending ? "Reservando..." : "Reservar"}
            </button>
          )}
        </form>
      )}
    </div>
  );
}
