/**
 * features/comision/pages/ConfigUmbralPage.tsx
 *
 * Formulario para configurar el umbral de aprobación de la materia.
 * Carga el valor actual al montar y hace PATCH al guardar.
 *
 * Permiso requerido: calificaciones:importar (guard en router)
 */
import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useUmbral, usePatchUmbral } from "../hooks/useUmbral";
import { umbralFormSchema, type UmbralForm } from "../types";

export function ConfigUmbralPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();

  const { data, isLoading, isError, refetch } = useUmbral(materiaId);
  const patchMutation = usePatchUmbral(materiaId);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<UmbralForm>({
    resolver: zodResolver(umbralFormSchema),
    defaultValues: {
      porcentaje: 0,
      ventana_dias: null,
    },
  });

  // Pre-populate form once data loads
  useEffect(() => {
    if (data) {
      reset({
        porcentaje: data.porcentaje,
        ventana_dias: data.ventana_dias,
      });
    }
  }, [data, reset]);

  function onSubmit(values: UmbralForm) {
    patchMutation.mutate({
      porcentaje: values.porcentaje,
      ventana_dias: values.ventana_dias,
    });
  }

  return (
    <div className="max-w-md">
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Configurar Umbral
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Definí el porcentaje mínimo de aprobación y la ventana temporal para
        detectar alumnos atrasados.
      </p>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando configuración...
        </div>
      )}

      {isError && (
        <div className="text-center py-8">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar la configuración.
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {(data || !isLoading) && !isError && (
        <form
          onSubmit={(e) => void handleSubmit(onSubmit)(e)}
          className="space-y-5"
        >
          <div>
            <label
              htmlFor="porcentaje"
              className="block text-sm font-medium text-neutral-700 mb-1"
            >
              Porcentaje mínimo (%)
            </label>
            <input
              id="porcentaje"
              type="number"
              step="1"
              {...register("porcentaje", { valueAsNumber: true })}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="60"
            />
            {errors.porcentaje && (
              <p className="mt-1 text-xs text-red-600">
                {errors.porcentaje.message}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="ventana_dias"
              className="block text-sm font-medium text-neutral-700 mb-1"
            >
              Ventana de días{" "}
              <span className="font-normal text-neutral-400">(opcional)</span>
            </label>
            <input
              id="ventana_dias"
              type="number"
              step="1"
              {...register("ventana_dias", {
                setValueAs: (v: string) =>
                  v === "" || v === null ? null : parseInt(v, 10),
              })}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="30"
            />
            <p className="mt-1 text-xs text-neutral-400">
              Dejá vacío para no usar ventana temporal.
            </p>
            {errors.ventana_dias && (
              <p className="mt-1 text-xs text-red-600">
                {errors.ventana_dias.message}
              </p>
            )}
          </div>

          <div className="flex items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={patchMutation.isPending || !isDirty}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {patchMutation.isPending ? "Guardando..." : "Guardar cambios"}
            </button>

            {patchMutation.isSuccess && (
              <p className="text-sm text-green-600">
                Umbral actualizado correctamente.
              </p>
            )}

            {patchMutation.isError && (
              <p className="text-sm text-red-600">
                Error al guardar. Intentá de nuevo.
              </p>
            )}
          </div>
        </form>
      )}
    </div>
  );
}
