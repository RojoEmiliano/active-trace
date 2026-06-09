import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { asignacionMasivaFormSchema, type AsignacionMasivaForm } from "../types";
import { useMasivaAsignacion } from "../hooks/useEquipos";

export function AsignacionMasivaPage() {
  const navigate = useNavigate();
  const mutation = useMasivaAsignacion();

  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
  } = useForm<AsignacionMasivaForm>({
    resolver: zodResolver(asignacionMasivaFormSchema),
    defaultValues: { usuario_ids: [], rol_id: "", desde: "" },
  });

  function onSubmit(values: AsignacionMasivaForm) {
    mutation.mutate(
      {
        usuario_ids: values.usuario_ids,
        rol_id: values.rol_id,
        materia_id: values.materia_id,
        carrera_id: values.carrera_id,
        cohorte_id: values.cohorte_id,
        desde: values.desde,
        hasta: values.hasta,
      },
      { onSuccess: () => void navigate("/coordinacion/equipos") }
    );
  }

  return (
    <div className="max-w-lg">
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Asignación masiva</h1>

      <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
        <div>
          <label htmlFor="rol_id" className="block text-sm font-medium text-neutral-700 mb-1">
            Rol
          </label>
          <select
            id="rol_id"
            {...register("rol_id")}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          >
            <option value="">Seleccioná un rol</option>
            <option value="profesor">Profesor</option>
            <option value="tutor">Tutor</option>
            <option value="nexo">Nexo</option>
            <option value="coordinador">Coordinador</option>
          </select>
          {errors.rol_id && (
            <p className="mt-1 text-xs text-red-600">{errors.rol_id.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="desde" className="block text-sm font-medium text-neutral-700 mb-1">
            Vigencia desde
          </label>
          <input
            id="desde"
            type="date"
            {...register("desde")}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
          {errors.desde && (
            <p className="mt-1 text-xs text-red-600">{errors.desde.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="hasta" className="block text-sm font-medium text-neutral-700 mb-1">
            Vigencia hasta <span className="font-normal text-neutral-400">(opcional)</span>
          </label>
          <input
            id="hasta"
            type="date"
            {...register("hasta")}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>

        <div className="flex gap-3 pt-2">
          <button
            type="submit"
            disabled={mutation.isPending || !isDirty}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? "Guardando..." : "Asignar docentes"}
          </button>

          {mutation.isSuccess && (
            <p className="text-sm text-green-600 self-center">
              Asignaciones creadas correctamente.
            </p>
          )}
          {mutation.isError && (
            <p className="text-sm text-red-600 self-center">
              Error al guardar. Intentá de nuevo.
            </p>
          )}
        </div>
      </form>
    </div>
  );
}
