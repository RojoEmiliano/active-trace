import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { clonarEquipoFormSchema, type ClonarEquipoForm } from "../types";
import { useClonarEquipo } from "../hooks/useEquipos";
import { BackToEquipos } from "../components/BackToEquipos";

export function ClonarEquipoPage() {
  const navigate = useNavigate();
  const mutation = useClonarEquipo();

  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
  } = useForm<ClonarEquipoForm>({
    resolver: zodResolver(clonarEquipoFormSchema),
    defaultValues: {
      materia_id_origen: "",
      carrera_id_origen: "",
      cohorte_id_origen: "",
      materia_id_destino: "",
      carrera_id_destino: "",
      cohorte_id_destino: "",
      desde_nuevo: "",
    },
  });

  function onSubmit(values: ClonarEquipoForm) {
    mutation.mutate(values, {
      onSuccess: () => void navigate("/coordinacion/equipos"),
    });
  }

  return (
    <div className="max-w-lg">
      <BackToEquipos />
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Clonar equipo docente</h1>

      <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
        <fieldset className="border border-neutral-200 rounded-lg p-4">
          <legend className="text-sm font-medium text-neutral-700 px-1">Origen</legend>
          <div className="space-y-3">
            {(["materia_id_origen", "carrera_id_origen", "cohorte_id_origen"] as const).map(
              (field) => (
                <div key={field}>
                  <label htmlFor={field} className="block text-xs font-medium text-neutral-600 mb-1 capitalize">
                    {field.replace("_id_origen", "").replace("_", " ")}
                  </label>
                  <input
                    id={field}
                    type="text"
                    {...register(field)}
                    placeholder={`ID de ${field.replace("_id_origen", "")}`}
                    className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm"
                  />
                  {errors[field] && (
                    <p className="mt-1 text-xs text-red-600">{errors[field]?.message}</p>
                  )}
                </div>
              )
            )}
          </div>
        </fieldset>

        <fieldset className="border border-neutral-200 rounded-lg p-4">
          <legend className="text-sm font-medium text-neutral-700 px-1">Destino</legend>
          <div className="space-y-3">
            {(["materia_id_destino", "carrera_id_destino", "cohorte_id_destino"] as const).map(
              (field) => (
                <div key={field}>
                  <label htmlFor={field} className="block text-xs font-medium text-neutral-600 mb-1 capitalize">
                    {field.replace("_id_destino", "").replace("_", " ")}
                  </label>
                  <input
                    id={field}
                    type="text"
                    {...register(field)}
                    placeholder={`ID de ${field.replace("_id_destino", "")}`}
                    className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm"
                  />
                  {errors[field] && (
                    <p className="mt-1 text-xs text-red-600">{errors[field]?.message}</p>
                  )}
                </div>
              )
            )}
            <div>
              <label htmlFor="desde_nuevo" className="block text-xs font-medium text-neutral-600 mb-1">
                Nueva vigencia desde
              </label>
              <input
                id="desde_nuevo"
                type="date"
                {...register("desde_nuevo")}
                className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm"
              />
              {errors.desde_nuevo && (
                <p className="mt-1 text-xs text-red-600">{errors.desde_nuevo.message}</p>
              )}
            </div>
          </div>
        </fieldset>

        <div className="flex gap-3 pt-2">
          <button
            type="submit"
            disabled={mutation.isPending || !isDirty}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? "Clonando..." : "Clonar equipo"}
          </button>

          {mutation.isSuccess && (
            <p className="text-sm text-green-600 self-center">Equipo clonado correctamente.</p>
          )}
          {mutation.isError && (
            <p className="text-sm text-red-600 self-center">Error al clonar. Intentá de nuevo.</p>
          )}
        </div>
      </form>
    </div>
  );
}
