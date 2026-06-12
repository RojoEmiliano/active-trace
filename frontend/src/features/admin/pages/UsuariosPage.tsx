import { useState } from "react";
import { useUsuariosAdmin, useUpdateUsuarioEstado, useUpdateUsuarioFacturador, useCreateUsuario } from "../hooks/useAdmin";

interface NuevoUsuarioForm {
  email: string;
  password: string;
  nombre: string;
  apellidos: string;
  regional: string;
  legajo: string;
  facturador: boolean;
}

const FORM_INICIAL: NuevoUsuarioForm = {
  email: "",
  password: "",
  nombre: "",
  apellidos: "",
  regional: "",
  legajo: "",
  facturador: false,
};

export function UsuariosPage() {
  const [search, setSearch] = useState("");
  const [estado, setEstado] = useState<"" | "activo" | "inactivo">("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<NuevoUsuarioForm>(FORM_INICIAL);
  const [formError, setFormError] = useState<string | null>(null);

  const filtros = {
    ...(search ? { search } : {}),
    ...(estado ? { estado } : {}),
  };

  const { data, isLoading } = useUsuariosAdmin(filtros);
  const updateEstadoMutation = useUpdateUsuarioEstado();
  const updateFacturadorMutation = useUpdateUsuarioFacturador();
  const createMutation = useCreateUsuario();

  function toggleEstado(id: string, estadoActual: "activo" | "inactivo") {
    const nuevoEstado = estadoActual === "activo" ? "inactivo" : "activo";
    updateEstadoMutation.mutate({ id, estado: nuevoEstado });
  }

  function toggleFacturador(id: string, actual: boolean) {
    updateFacturadorMutation.mutate({ id, facturador: !actual });
  }

  function handleField(e: React.ChangeEvent<HTMLInputElement>) {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!form.email || !form.password) {
      setFormError("Email y contraseña son obligatorios.");
      return;
    }
    const payload = {
      email: form.email,
      password: form.password,
      ...(form.nombre ? { nombre: form.nombre } : {}),
      ...(form.apellidos ? { apellidos: form.apellidos } : {}),
      ...(form.regional ? { regional: form.regional } : {}),
      ...(form.legajo ? { legajo: form.legajo } : {}),
      facturador: form.facturador,
    };
    createMutation.mutate(payload, {
      onSuccess: () => {
        setForm(FORM_INICIAL);
        setShowForm(false);
      },
      onError: (err: unknown) => {
        const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
        setFormError(detail ?? "No se pudo crear el usuario.");
      },
    });
  }

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Usuarios</h1>
        <button
          onClick={() => { setShowForm((v) => !v); setFormError(null); }}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          {showForm ? "Cancelar" : "Nuevo usuario"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nuevo usuario</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Email *</label>
              <input name="email" value={form.email} onChange={handleField} type="email" required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Contraseña *</label>
              <input name="password" value={form.password} onChange={handleField} type="password" required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
              <input name="nombre" value={form.nombre} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Apellidos</label>
              <input name="apellidos" value={form.apellidos} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Regional</label>
              <input name="regional" value={form.regional} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo</label>
              <input name="legajo" value={form.legajo} onChange={handleField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div className="col-span-2 flex items-center gap-2">
              <input name="facturador" id="nuevo-facturador" type="checkbox" checked={form.facturador} onChange={handleField}
                className="h-4 w-4 rounded border-neutral-300" />
              <label htmlFor="nuevo-facturador" className="text-sm text-neutral-700">
                Facturador (emite facturas en lugar de recibir liquidación)
              </label>
            </div>
          </div>
          {formError && <p className="mt-3 text-sm text-red-600">{formError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? "Creando..." : "Crear usuario"}
            </button>
          </div>
        </form>
      )}

      <div className="flex gap-4 mb-4">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por nombre o email..."
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm flex-1"
        />
        <select
          value={estado}
          onChange={(e) => setEstado(e.target.value as "" | "activo" | "inactivo")}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        >
          <option value="">Todos los estados</option>
          <option value="activo">Activo</option>
          <option value="inactivo">Inactivo</option>
        </select>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando usuarios...</p>}
      {!isLoading && (!data || data.length === 0) && <p className="text-sm text-neutral-400 py-8 text-center">No hay usuarios que coincidan con los filtros.</p>}

      {!isLoading && data && data.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Nombre</th>
              <th className="px-4 py-3 font-medium">Email</th>
              <th className="px-4 py-3 font-medium">Estado</th>
              <th className="px-4 py-3 font-medium">Facturador</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.map((usuario) => (
              <tr key={usuario.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-medium">
                  {[usuario.apellidos, usuario.nombre].filter(Boolean).join(", ") || "—"}
                </td>
                <td className="px-4 py-3 text-neutral-500">{usuario.email}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${usuario.estado === "activo" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"}`}>
                    {usuario.estado}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {usuario.facturador && (
                    <span className="px-2 py-0.5 bg-purple-100 text-purple-700 rounded-full text-xs font-medium">
                      factura
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 flex gap-3">
                  <button
                    onClick={() => toggleEstado(usuario.id, usuario.estado)}
                    disabled={updateEstadoMutation.isPending}
                    className="text-xs text-neutral-500 hover:underline disabled:opacity-50"
                  >
                    {usuario.estado === "activo" ? "Desactivar" : "Activar"}
                  </button>
                  <button
                    onClick={() => toggleFacturador(usuario.id, usuario.facturador ?? false)}
                    disabled={updateFacturadorMutation.isPending}
                    className={`text-xs hover:underline disabled:opacity-50 ${usuario.facturador ? "text-purple-600" : "text-neutral-400"}`}
                  >
                    {usuario.facturador ? "Quitar factura" : "Activar factura"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
