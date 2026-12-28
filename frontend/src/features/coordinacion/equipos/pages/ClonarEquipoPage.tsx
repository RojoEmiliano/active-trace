import { useForm, type UseFormRegisterReturn } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { clonarEquipoFormSchema, type ClonarEquipoForm } from "../types";
import { useClonarEquipo } from "../hooks/useEquipos";
import { BackToEquipos } from "../components/BackToEquipos";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";
import { useCohortes, useMaterias } from "@/shared/hooks";

export function ClonarEquipoPage() {
  const navigate = useNavigate();
  const mutation = useClonarEquipo();
  const { data: materias = [] } = useMaterias();
  const { data: cohortes = [] } = useCohortes();

  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
  } = useForm<ClonarEquipoForm>({
    resolver: zodResolver(clonarEquipoFormSchema),
    defaultValues: {
      materia_id_origen: "",
      cohorte_id_origen: "",
      materia_id_destino: "",
      cohorte_id_destino: "",
      desde_nuevo: "",
    },
  });

  function onSubmit(values: ClonarEquipoForm) {
    const carreraDe = (id: string) => cohortes.find((c) => c.id === id)?.carrera_id ?? "";
    mutation.mutate({
      ...values,
      carrera_id_origen: carreraDe(values.cohorte_id_origen),
      carrera_id_destino: carreraDe(values.cohorte_id_destino),
    }, {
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
            <CampoLista id="materia_id_origen" label="Materia" opciones={materias} error={errors.materia_id_origen?.message} campo={register("materia_id_origen")} />
            <CampoLista id="cohorte_id_origen" label="Cohorte" opciones={cohortes} error={errors.cohorte_id_origen?.message} campo={register("cohorte_id_origen")} />
          </div>
        </fieldset>

        <fieldset className="border border-neutral-200 rounded-lg p-4">
          <legend className="text-sm font-medium text-neutral-700 px-1">Destino</legend>
          <div className="space-y-3">
            <CampoLista id="materia_id_destino" label="Materia" opciones={materias} error={errors.materia_id_destino?.message} campo={register("materia_id_destino")} />
            <CampoLista id="cohorte_id_destino" label="Cohorte" opciones={cohortes} error={errors.cohorte_id_destino?.message} campo={register("cohorte_id_destino")} />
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
            <ErrorGuardado errores={[mutation.error]} />
          )}
        </div>
      </form>
    </div>
  );
}

interface CampoListaProps {
  id: string;
  label: string;
  opciones: { id: string; nombre: string }[];
  error?: string;
  campo: UseFormRegisterReturn;
}

function CampoLista({ id, label, opciones, error, campo }: CampoListaProps) {
  return (
    <div>
      <label htmlFor={id} className="block text-xs font-medium text-neutral-600 mb-1">
        {label}
      </label>
      <select id={id} {...campo} className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm">
        <option value="">Seleccioná una opción</option>
        {opciones.map((o) => (
          <option key={o.id} value={o.id}>{o.nombre}</option>
        ))}
      </select>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}
