import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  salarioBaseFormSchema,
  salarioPlusFormSchema,
  type SalarioBaseForm,
  type SalarioPlusForm,
  type SalarioBase,
  type SalarioPlus,
} from "../types";
import {
  useGrillaBase,
  useCreateGrillaBase,
  useUpdateGrillaBase,
  useDeleteGrillaBase,
  useGrillaPlus,
  useCreateGrillaPlus,
  useUpdateGrillaPlus,
  useDeleteGrillaPlus,
} from "../hooks/useLiquidaciones";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";

type Tab = "base" | "plus";
type Mode = "list" | "create" | "edit";

const ROLES = ["PROFESOR", "TUTOR", "NEXO", "COORDINADOR"] as const;

function formatPesos(n: number) {
  return new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS" }).format(n);
}

export function GrillaSalarialPage() {
  const [tab, setTab] = useState<Tab>("base");

  return (
    <div className="max-w-4xl">
      <Link to="/liquidaciones" className="inline-flex items-center gap-1 text-sm text-blue-600 hover:underline mb-4">
        ← Volver a Liquidaciones
      </Link>
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Grilla Salarial</h1>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-neutral-200 mb-6">
        <button
          onClick={() => setTab("base")}
          className={`px-4 py-2 text-sm font-medium rounded-t-lg ${
            tab === "base"
              ? "bg-white border border-b-white border-neutral-200 text-blue-600"
              : "text-neutral-500 hover:text-neutral-700"
          }`}
        >
          Salario Base
        </button>
        <button
          onClick={() => setTab("plus")}
          className={`px-4 py-2 text-sm font-medium rounded-t-lg ${
            tab === "plus"
              ? "bg-white border border-b-white border-neutral-200 text-blue-600"
              : "text-neutral-500 hover:text-neutral-700"
          }`}
        >
          Plus
        </button>
      </div>

      {tab === "base" ? <GrillaBaseTab /> : <GrillaPlusTab />}
    </div>
  );
}

function GrillaBaseTab() {
  const { data, isLoading } = useGrillaBase();
  const createMutation = useCreateGrillaBase();
  const updateMutation = useUpdateGrillaBase();
  const deleteMutation = useDeleteGrillaBase();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<SalarioBase | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SalarioBaseForm>({
    resolver: zodResolver(salarioBaseFormSchema),
    defaultValues: { rol: "PROFESOR", monto: 0, desde: "" },
  });

  function openCreate() {
    createMutation.reset();
    updateMutation.reset();
    reset({ rol: "PROFESOR", monto: 0, desde: "" });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(item: SalarioBase) {
    createMutation.reset();
    updateMutation.reset();
    reset({ rol: item.rol as SalarioBaseForm["rol"], monto: item.monto, desde: item.desde, hasta: item.hasta ?? "" });
    setEditTarget(item);
    setMode("edit");
  }

  function onSubmit(values: SalarioBaseForm) {
    if (mode === "create") {
      createMutation.mutate(values, { onSuccess: () => setMode("list") });
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate({ id: editTarget.id, payload: { ...values, hasta: values.hasta ?? "" } }, { onSuccess: () => setMode("list") });
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-md">
        <h2 className="text-base font-semibold text-neutral-700 mb-4">
          {mode === "create" ? "Nuevo salario base" : "Editar salario base"}
        </h2>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="base-rol" className="block text-sm font-medium text-neutral-700 mb-1">Rol</label>
            <select id="base-rol" {...register("rol")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            {errors.rol && <p className="mt-1 text-xs text-red-600">{errors.rol.message}</p>}
          </div>
          <div>
            <label htmlFor="base-monto" className="block text-sm font-medium text-neutral-700 mb-1">Monto ($)</label>
            <input id="base-monto" type="number" step="0.01" {...register("monto", { valueAsNumber: true })} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.monto && <p className="mt-1 text-xs text-red-600">{errors.monto.message}</p>}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="base-desde" className="block text-sm font-medium text-neutral-700 mb-1">Desde</label>
              <input id="base-desde" type="date" {...register("desde")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
              {errors.desde && <p className="mt-1 text-xs text-red-600">{errors.desde.message}</p>}
            </div>
            <div>
              <label htmlFor="base-hasta" className="block text-sm font-medium text-neutral-700 mb-1">Hasta (opcional)</label>
              <input id="base-hasta" type="date" {...register("hasta")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
          </div>
          <ErrorGuardado errores={[createMutation.error, updateMutation.error]} />
          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={createMutation.isPending || updateMutation.isPending} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending || updateMutation.isPending ? "Guardando..." : "Guardar"}
            </button>
            <button type="button" onClick={() => setMode("list")} className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50">
              Cancelar
            </button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <>
      <div className="flex justify-between items-center mb-4">
        <p className="text-sm text-neutral-500">Montos base por rol vigentes</p>
        <button onClick={openCreate} className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Nuevo
        </button>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando grilla base...</p>}
      {!isLoading && data && data.length === 0 && <p className="text-sm text-neutral-400 py-8 text-center">No hay entradas de salario base.</p>}
      {!isLoading && data && data.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Rol</th>
              <th className="px-4 py-3 font-medium text-right">Monto</th>
              <th className="px-4 py-3 font-medium">Desde</th>
              <th className="px-4 py-3 font-medium">Hasta</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.map((item) => (
              <tr key={item.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-medium">{item.rol}</td>
                <td className="px-4 py-3 text-right">{formatPesos(item.monto)}</td>
                <td className="px-4 py-3">{item.desde}</td>
                <td className="px-4 py-3 text-neutral-400">{item.hasta ?? "—"}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-3">
                    <button onClick={() => openEdit(item)} className="text-xs text-blue-600 hover:underline">Editar</button>
                    <button onClick={() => deleteMutation.mutate(item.id)} className="text-xs text-red-600 hover:underline">Eliminar</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function GrillaPlusTab() {
  const { data, isLoading } = useGrillaPlus();
  const createMutation = useCreateGrillaPlus();
  const updateMutation = useUpdateGrillaPlus();
  const deleteMutation = useDeleteGrillaPlus();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<SalarioPlus | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SalarioPlusForm>({
    resolver: zodResolver(salarioPlusFormSchema),
    defaultValues: { grupo: "", rol: "PROFESOR", descripcion: "", monto: 0, desde: "" },
  });

  function openCreate() {
    createMutation.reset();
    updateMutation.reset();
    reset({ grupo: "", rol: "PROFESOR", descripcion: "", monto: 0, desde: "" });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(item: SalarioPlus) {
    createMutation.reset();
    updateMutation.reset();
    reset({
      grupo: item.grupo,
      rol: item.rol as SalarioPlusForm["rol"],
      descripcion: item.descripcion ?? "",
      monto: item.monto,
      desde: item.desde,
      hasta: item.hasta ?? "",
    });
    setEditTarget(item);
    setMode("edit");
  }

  function onSubmit(values: SalarioPlusForm) {
    if (mode === "create") {
      createMutation.mutate(values, { onSuccess: () => setMode("list") });
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate({ id: editTarget.id, payload: { ...values, hasta: values.hasta ?? "" } }, { onSuccess: () => setMode("list") });
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-md">
        <h2 className="text-base font-semibold text-neutral-700 mb-4">
          {mode === "create" ? "Nuevo plus" : "Editar plus"}
        </h2>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="plus-grupo" className="block text-sm font-medium text-neutral-700 mb-1">Grupo</label>
            <input id="plus-grupo" {...register("grupo")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.grupo && <p className="mt-1 text-xs text-red-600">{errors.grupo.message}</p>}
          </div>
          <div>
            <label htmlFor="plus-rol" className="block text-sm font-medium text-neutral-700 mb-1">Rol</label>
            <select id="plus-rol" {...register("rol")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="plus-desc" className="block text-sm font-medium text-neutral-700 mb-1">Descripción (opcional)</label>
            <input id="plus-desc" {...register("descripcion")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="plus-monto" className="block text-sm font-medium text-neutral-700 mb-1">Monto ($)</label>
            <input id="plus-monto" type="number" step="0.01" {...register("monto", { valueAsNumber: true })} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.monto && <p className="mt-1 text-xs text-red-600">{errors.monto.message}</p>}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="plus-desde" className="block text-sm font-medium text-neutral-700 mb-1">Desde</label>
              <input id="plus-desde" type="date" {...register("desde")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
              {errors.desde && <p className="mt-1 text-xs text-red-600">{errors.desde.message}</p>}
            </div>
            <div>
              <label htmlFor="plus-hasta" className="block text-sm font-medium text-neutral-700 mb-1">Hasta (opcional)</label>
              <input id="plus-hasta" type="date" {...register("hasta")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
          </div>
          <ErrorGuardado errores={[createMutation.error, updateMutation.error]} />
          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={createMutation.isPending || updateMutation.isPending} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending || updateMutation.isPending ? "Guardando..." : "Guardar"}
            </button>
            <button type="button" onClick={() => setMode("list")} className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50">
              Cancelar
            </button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <>
      <div className="flex justify-between items-center mb-4">
        <p className="text-sm text-neutral-500">Plus adicionales por grupo/rol</p>
        <button onClick={openCreate} className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Nuevo
        </button>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando grilla plus...</p>}
      {!isLoading && data && data.length === 0 && <p className="text-sm text-neutral-400 py-8 text-center">No hay plus configurados.</p>}
      {!isLoading && data && data.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Grupo</th>
              <th className="px-4 py-3 font-medium">Rol</th>
              <th className="px-4 py-3 font-medium">Descripción</th>
              <th className="px-4 py-3 font-medium text-right">Monto</th>
              <th className="px-4 py-3 font-medium">Desde</th>
              <th className="px-4 py-3 font-medium">Hasta</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.map((item) => (
              <tr key={item.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3">{item.grupo}</td>
                <td className="px-4 py-3">{item.rol}</td>
                <td className="px-4 py-3 text-neutral-500">{item.descripcion ?? "—"}</td>
                <td className="px-4 py-3 text-right">{formatPesos(item.monto)}</td>
                <td className="px-4 py-3">{item.desde}</td>
                <td className="px-4 py-3 text-neutral-400">{item.hasta ?? "—"}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-3">
                    <button onClick={() => openEdit(item)} className="text-xs text-blue-600 hover:underline">Editar</button>
                    <button onClick={() => deleteMutation.mutate(item.id)} className="text-xs text-red-600 hover:underline">Eliminar</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
