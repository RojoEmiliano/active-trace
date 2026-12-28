/**
 * features/comision/pages/ConfigUmbralPage.tsx
 *
 * Formulario para configurar el umbral de aprobación de la materia.
 * Resuelve el asignacion_id desde useMisAsignaciones() usando el materiaId de la URL.
 *
 * Ruta: /comision/:materiaId/umbral
 * Permiso requerido: calificaciones:importar (guard en router)
 */
import { useEffect, useMemo } from "react";
import { useParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useUmbral, useSaveUmbral } from "../hooks/useUmbral";
import { umbralFormSchema, type UmbralForm } from "../types";
import { useMisAsignaciones } from "@/features/coordinacion/equipos/hooks/useEquipos";
import { BackToHub } from "../components/BackToHub";

export function ConfigUmbralPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();

  const {
    data: asignaciones = [],
    isLoading: cargandoAsignaciones,
    isError: fallaronAsignaciones,
    refetch: recargarAsignaciones,
  } = useMisAsignaciones();

  const asignacion = useMemo(
    () =>
      asignaciones.find(
        (a) => a.materia_id === materiaId && a.estado_vigencia === "vigente"
      ) ?? null,
    [asignaciones, materiaId]
  );
  const asignacionId = asignacion?.id ?? null;

  const umbral = useUmbral(asignacionId);
  const { data } = umbral;
  const isLoading = cargandoAsignaciones || umbral.isLoading;
  const isError = fallaronAsignaciones || umbral.isError;
  const saveMutation = useSaveUmbral(asignacionId);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<UmbralForm>({
    resolver: zodResolver(umbralFormSchema),
    defaultValues: {
      umbral_pct: 60,
      valores_aprobatorios: "Satisfactorio, Supera lo esperado",
    },
  });

  useEffect(() => {
    if (data) {
      reset({
        umbral_pct: data.umbral_pct,
        valores_aprobatorios: data.valores_aprobatorios.join(", "),
      });
    }
  }, [data, reset]);

  function onSubmit(values: UmbralForm) {
    if (!data) return;
    const valoresLista = values.valores_aprobatorios
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    saveMutation.mutate({
      current: data,
      materiaId,
      payload: {
        umbral_pct: values.umbral_pct,
        valores_aprobatorios: valoresLista,
      },
    });
  }

  if (!asignacionId && !isLoading && !isError) {
    return (
      <div className="max-w-md">
        <h1 className="text-xl font-bold text-neutral-800 mb-1">Configurar Umbral</h1>
        <p className="text-sm text-neutral-500 mt-2">
          No tenés una asignación vigente para esta materia.
        </p>
      </div>
    );
  }

  return (
    <div className="max-w-md">
      <BackToHub />
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Configurar Umbral
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Definí el porcentaje mínimo de aprobación y los valores textuales considerados aprobatorios.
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
            onClick={() => void (fallaronAsignaciones ? recargarAsignaciones() : umbral.refetch())}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {data && !isError && (
        <form
          onSubmit={(e) => void handleSubmit(onSubmit)(e)}
          className="space-y-5"
        >
          <div>
            <label
              htmlFor="umbral_pct"
              className="block text-sm font-medium text-neutral-700 mb-1"
            >
              Porcentaje mínimo (%)
            </label>
            <input
              id="umbral_pct"
              type="number"
              step="1"
              {...register("umbral_pct", { valueAsNumber: true })}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="60"
            />
            {errors.umbral_pct && (
              <p className="mt-1 text-xs text-red-600">
                {errors.umbral_pct.message}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="valores_aprobatorios"
              className="block text-sm font-medium text-neutral-700 mb-1"
            >
              Valores textuales aprobatorios
            </label>
            <input
              id="valores_aprobatorios"
              type="text"
              {...register("valores_aprobatorios")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Satisfactorio, Supera lo esperado"
            />
            <p className="mt-1 text-xs text-neutral-400">
              Separados por coma. Se usan para calificaciones textuales del LMS.
            </p>
            {errors.valores_aprobatorios && (
              <p className="mt-1 text-xs text-red-600">
                {errors.valores_aprobatorios.message}
              </p>
            )}
          </div>

          <div className="flex items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={saveMutation.isPending || !isDirty}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {saveMutation.isPending ? "Guardando..." : "Guardar cambios"}
            </button>

            {saveMutation.isSuccess && (
              <p className="text-sm text-green-600">
                Umbral actualizado correctamente.
              </p>
            )}

            {saveMutation.isError && (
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
