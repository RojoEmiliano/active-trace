/**
 * features/comision/pages/ComunicarAtrasadosPage.tsx
 *
 * FL-02 paso 7 / FL-04 Parte A: selección de destinatarios, preview del mensaje,
 * envío y tracking del estado de cada comunicación.
 *
 * Permiso requerido: comunicaciones:enviar (guard en router)
 */
import { useState } from "react";
import { Link, useParams, useLocation } from "react-router-dom";
import { BackToHub } from "../components/BackToHub";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { MensajePreview } from "../components/MensajePreview";
import { EstadoBadge } from "../components/EstadoBadge";
import { useCrearComunicaciones, useComunicaciones } from "../hooks/useComunicaciones";
import { useAsignacionVigente } from "../hooks/useAsignacionVigente";
import { comunicarFormSchema, type ComunicarForm } from "../types";

interface LocationState {
  alumnoIds?: string[];
}

export function ComunicarAtrasadosPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();
  const location = useLocation();
  const locationState = location.state as LocationState | null;

  const [showPreview, setShowPreview] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<ComunicarForm>({
    resolver: zodResolver(comunicarFormSchema),
    defaultValues: {
      alumno_ids: locationState?.alumnoIds ?? [],
      asunto: "",
      cuerpo: "",
    },
  });

  const asignacion = useAsignacionVigente(materiaId);
  const seleccionados = locationState?.alumnoIds?.length ?? 0;
  const asunto = watch("asunto");
  const cuerpo = watch("cuerpo");

  const crearMutation = useCrearComunicaciones(materiaId);
  const { data: comunicaciones } = useComunicaciones(materiaId);

  function onSubmit(values: ComunicarForm) {
    crearMutation.mutate({
      materia_id: materiaId,
      alumno_ids: values.alumno_ids,
      plantilla: { asunto: values.asunto, cuerpo: values.cuerpo },
    });
  }

  return (
    <div className="max-w-2xl">
      <BackToHub />
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Comunicar a Atrasados
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Redactá y enviá el mensaje. Cada alumno recibirá un mensaje individual.
      </p>

      {seleccionados > 0 ? (
        <p className="text-sm text-neutral-700 mb-4">
          {seleccionados === 1 ? "1 alumno seleccionado" : `${seleccionados} alumnos seleccionados`}
        </p>
      ) : (
        <p className="text-sm text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3 mb-4">
          Primero elegí a quiénes les vas a escribir.{" "}
          <Link
            to={
              asignacion?.cohorte_id
                ? `/comision/${asignacion.cohorte_id}/${materiaId}/atrasados`
                : "/comision"
            }
            className="font-medium underline"
          >
            Seleccionar alumnos atrasados
          </Link>
        </p>
      )}

      <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
        <div>
          <label
            htmlFor="asunto"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Asunto
          </label>
          <input
            id="asunto"
            type="text"
            {...register("asunto")}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="Asunto del mensaje..."
          />
          {errors.asunto && (
            <p className="mt-1 text-xs text-red-600">{errors.asunto.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="cuerpo"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Cuerpo del mensaje
          </label>
          <textarea
            id="cuerpo"
            {...register("cuerpo")}
            rows={6}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
            placeholder="Escribí el mensaje aquí..."
          />
          {errors.cuerpo && (
            <p className="mt-1 text-xs text-red-600">{errors.cuerpo.message}</p>
          )}
        </div>

        {errors.alumno_ids && (
          <p className="text-xs text-red-600">{errors.alumno_ids.message}</p>
        )}

        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => setShowPreview((v) => !v)}
            disabled={!asunto && !cuerpo}
            className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50 disabled:opacity-50"
          >
            {showPreview ? "Ocultar vista previa" : "Vista previa"}
          </button>
          <button
            type="submit"
            disabled={crearMutation.isPending || crearMutation.isSuccess || seleccionados === 0}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {crearMutation.isPending ? "Enviando..." : "Enviar mensajes"}
          </button>
        </div>

        {crearMutation.isError && (
          <p className="text-sm text-red-600">
            Error al enviar los mensajes. Intentá de nuevo.
          </p>
        )}

        {crearMutation.isSuccess && (
          <p className="text-sm text-green-600">
            Mensajes encolados correctamente.
          </p>
        )}
      </form>

      {showPreview && (asunto || cuerpo) && (
        <div className="mt-6">
          <h2 className="text-sm font-semibold text-neutral-700 mb-2">
            Vista previa del mensaje
          </h2>
          <MensajePreview asunto={asunto} cuerpo={cuerpo} />
        </div>
      )}

      {comunicaciones && comunicaciones.length > 0 && (
        <div className="mt-8">
          <h2 className="text-sm font-semibold text-neutral-700 mb-3">
            Estado de comunicaciones ({comunicaciones.length})
          </h2>
          <ul className="divide-y divide-neutral-100 border border-neutral-200 rounded-lg overflow-hidden">
            {comunicaciones.map((com) => (
              <li
                key={com.id}
                className="px-4 py-3 flex items-center justify-between text-sm"
              >
                <span className="text-neutral-700">{com.asunto}</span>
                <EstadoBadge estado={com.estado} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
