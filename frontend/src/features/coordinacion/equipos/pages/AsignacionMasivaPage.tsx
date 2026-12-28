import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { asignacionMasivaFormSchema, type AsignacionMasivaForm } from "../types";
import { useMasivaAsignacion, useRoles } from "../hooks/useEquipos";
import { useUsuariosAdmin } from "@/shared/hooks";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";
import { BackToEquipos } from "../components/BackToEquipos";

export function AsignacionMasivaPage() {
  const navigate = useNavigate();
  const mutation = useMasivaAsignacion();
  const { data: usuarios = [] } = useUsuariosAdmin();
  const { data: roles = [] } = useRoles();

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isDirty },
  } = useForm<AsignacionMasivaForm>({
    resolver: zodResolver(asignacionMasivaFormSchema),
    defaultValues: { usuario_ids: [], rol_id: "", desde: "" },
  });

  const usuarioIds = watch("usuario_ids");

  function handleMultiselectChange(e: React.ChangeEvent<HTMLSelectElement>) {
    const selectedIds = Array.from(e.target.selectedOptions).map(
      (opt) => opt.value
    );
    setValue("usuario_ids", selectedIds, { shouldDirty: true, shouldValidate: true });
  }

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

  const submitDisabled =
    mutation.isPending || !isDirty || usuarioIds.length === 0;

  return (
    <div className="max-w-lg">
      <BackToEquipos />
      <h1 className="text-xl font-bold text-neutral-800 mb-6">
        Asignación masiva
      </h1>

      <form
        onSubmit={(e) => void handleSubmit(onSubmit)(e)}
        className="space-y-4"
      >
        {/* Selector de usuarios */}
        <div>
          <label
            htmlFor="usuario_ids"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Docentes a asignar
          </label>
          <select
            id="usuario_ids"
            multiple
            onChange={handleMultiselectChange}
            aria-label="Docentes a asignar"
            size={Math.min(6, Math.max(3, usuarios.length))}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          >
            {usuarios.map((u) => (
              <option key={u.id} value={u.id}>
                {[u.apellidos, u.nombre].filter(Boolean).join(" ")} — {u.email}
              </option>
            ))}
          </select>
          {errors.usuario_ids && (
            <p className="mt-1 text-xs text-red-600">
              {errors.usuario_ids.message}
            </p>
          )}
        </div>

        {/* Rol */}
        <div>
          <label
            htmlFor="rol_id"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Rol
          </label>
          <select
            id="rol_id"
            {...register("rol_id")}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          >
            <option value="">Seleccioná un rol</option>
            {roles
              .filter((r) => r.nombre !== "ALUMNO")
              .map((r) => (
                <option key={r.id} value={r.id}>{r.nombre}</option>
              ))}
          </select>
          {errors.rol_id && (
            <p className="mt-1 text-xs text-red-600">{errors.rol_id.message}</p>
          )}
        </div>

        {/* Vigencia desde */}
        <div>
          <label
            htmlFor="desde"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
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

        {/* Vigencia hasta (opcional) */}
        <div>
          <label
            htmlFor="hasta"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Vigencia hasta{" "}
            <span className="font-normal text-neutral-400">(opcional)</span>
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
            disabled={submitDisabled}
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
            <ErrorGuardado errores={[mutation.error]} />
          )}
        </div>
      </form>
    </div>
  );
}
