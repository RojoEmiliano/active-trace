import { useEffect, useState } from "react";
import { usePerfilQuery, useUpdatePerfil } from "../hooks/usePerfil";

interface PerfilForm {
  nombre: string;
  apellidos: string;
  regional: string;
  legajo: string;
  legajo_profesional: string;
  banco: string;
  cbu: string;
  alias_cbu: string;
  facturador: boolean;
}

const FORM_VACIO: PerfilForm = {
  nombre: "", apellidos: "", regional: "", legajo: "",
  legajo_profesional: "", banco: "", cbu: "", alias_cbu: "", facturador: false,
};

export function PerfilPage() {
  const { data: perfil, isLoading, isError } = usePerfilQuery();
  const updateMutation = useUpdatePerfil();

  const [form, setForm] = useState<PerfilForm>(FORM_VACIO);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (!perfil) return;
    setForm({
      nombre: perfil.nombre ?? "",
      apellidos: perfil.apellidos ?? "",
      regional: perfil.regional ?? "",
      legajo: perfil.legajo ?? "",
      legajo_profesional: perfil.legajo_profesional ?? "",
      banco: perfil.banco ?? "",
      cbu: perfil.cbu ?? "",
      alias_cbu: perfil.alias_cbu ?? "",
      facturador: perfil.facturador,
    });
  }, [perfil]);

  function handleField(e: React.ChangeEvent<HTMLInputElement>) {
    const { name, value, type, checked } = e.target;
    setForm((p) => ({ ...p, [name]: type === "checkbox" ? checked : value }));
    setSaved(false);
    setSaveError(null);
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaved(false);
    setSaveError(null);
    updateMutation.mutate(
      {
        nombre: form.nombre || null,
        apellidos: form.apellidos || null,
        regional: form.regional || null,
        legajo: form.legajo || null,
        legajo_profesional: form.legajo_profesional || null,
        banco: form.banco || null,
        cbu: form.cbu || null,
        alias_cbu: form.alias_cbu || null,
        facturador: form.facturador,
      },
      {
        onSuccess: () => setSaved(true),
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setSaveError(detail ?? "Error al guardar. Revisá los datos.");
        },
      }
    );
  }

  if (isLoading) {
    return <p className="text-sm text-neutral-400 py-8 text-center">Cargando perfil...</p>;
  }

  if (isError || !perfil) {
    return <p className="text-sm text-red-600 py-8 text-center">Error al cargar el perfil.</p>;
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mi Perfil</h1>
        <p className="text-sm text-neutral-500 mt-1">Tus datos personales y bancarios.</p>
      </div>

      {/* Datos de cuenta (read-only) */}
      <div className="border border-neutral-200 rounded-lg p-5 mb-5 bg-neutral-50">
        <h2 className="text-sm font-semibold text-neutral-700 mb-3">Datos de cuenta</h2>
        <div className="grid grid-cols-2 gap-3 text-sm">
          <div>
            <span className="text-neutral-500">Email</span>
            <p className="font-medium text-neutral-800 mt-0.5">{perfil.email}</p>
          </div>
          {perfil.cuil && (
            <div>
              <span className="text-neutral-500">CUIL</span>
              <p className="font-medium text-neutral-800 mt-0.5">{perfil.cuil}</p>
            </div>
          )}
          {perfil.dni && (
            <div>
              <span className="text-neutral-500">DNI</span>
              <p className="font-medium text-neutral-800 mt-0.5">{perfil.dni}</p>
            </div>
          )}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Datos personales */}
        <div className="border border-neutral-200 rounded-lg p-5">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Datos personales</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
              <input name="nombre" value={form.nombre} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Tu nombre" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Apellidos</label>
              <input name="apellidos" value={form.apellidos} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Tus apellidos" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Regional</label>
              <input name="regional" value={form.regional} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Ej. Buenos Aires" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo</label>
              <input name="legajo" value={form.legajo} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Nro. de legajo" />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo profesional</label>
              <input name="legajo_profesional" value={form.legajo_profesional} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Nro. de matrícula / legajo profesional" />
            </div>
          </div>
        </div>

        {/* Datos bancarios */}
        <div className="border border-neutral-200 rounded-lg p-5">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Datos bancarios</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Banco</label>
              <input name="banco" value={form.banco} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="Nombre del banco" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">CBU</label>
              <input name="cbu" value={form.cbu} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="22 dígitos" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Alias CBU</label>
              <input name="alias_cbu" value={form.alias_cbu} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
                placeholder="alias.banco.ejemplo" />
            </div>
          </div>
        </div>

        {/* Facturación */}
        <div className="border border-neutral-200 rounded-lg p-5">
          <h2 className="text-sm font-semibold text-neutral-700 mb-3">Facturación</h2>
          <label className="flex items-center gap-3 cursor-pointer">
            <input type="checkbox" name="facturador" checked={form.facturador} onChange={handleField}
              className="rounded border-neutral-300 w-4 h-4" />
            <div>
              <span className="text-sm font-medium text-neutral-800">Soy facturador independiente</span>
              <p className="text-xs text-neutral-500 mt-0.5">
                Activá esta opción si emitís facturas en lugar de recibir liquidación por nómina.
              </p>
            </div>
          </label>
        </div>

        {/* Feedback */}
        {saved && (
          <p className="text-sm text-green-600 font-medium">Perfil guardado correctamente.</p>
        )}
        {saveError && (
          <p className="text-sm text-red-600">{saveError}</p>
        )}

        <button type="submit" disabled={updateMutation.isPending}
          className="px-5 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
          {updateMutation.isPending ? "Guardando..." : "Guardar cambios"}
        </button>
      </form>
    </div>
  );
}
