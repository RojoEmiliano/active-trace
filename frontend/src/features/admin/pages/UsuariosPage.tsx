import { useState, useEffect } from "react";
import {
  useUsuariosAdmin, useUsuarioAdminById, useUpdateUsuarioEstado,
  useUpdateUsuarioFacturador, useCreateUsuario, useUpdateUsuario,
} from "../hooks/useAdmin";
import { CrearUsuarioForm, type NuevoUsuarioForm } from "../components/CrearUsuarioForm";
import { EditarUsuarioForm, type EditUsuarioForm } from "../components/EditarUsuarioForm";

export function UsuariosPage() {
  const [search, setSearch] = useState("");
  const [estadoFiltro, setEstadoFiltro] = useState<"" | "activo" | "inactivo">("");
  const [showCrear, setShowCrear] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [editDefaults, setEditDefaults] = useState<EditUsuarioForm | null>(null);

  const filtros = {
    ...(search ? { search } : {}),
    ...(estadoFiltro ? { estado: estadoFiltro } : {}),
  };

  const { data, isLoading } = useUsuariosAdmin(filtros);
  const { data: usuarioDetalle, isLoading: loadingDetalle } = useUsuarioAdminById(editingId);
  const updateEstadoMutation = useUpdateUsuarioEstado();
  const updateFacturadorMutation = useUpdateUsuarioFacturador();
  const createMutation = useCreateUsuario();
  const updateMutation = useUpdateUsuario();

  useEffect(() => {
    if (usuarioDetalle) {
      setEditDefaults({
        nombre: usuarioDetalle.nombre ?? "",
        apellido: usuarioDetalle.apellidos ?? "",
        email: usuarioDetalle.email ?? "",
      });
    }
  }, [usuarioDetalle]);

  const errDetail = (err: unknown) =>
    (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;

  function handleCrear(values: NuevoUsuarioForm) {
    setApiError(null);
    createMutation.mutate(
      { email: values.email, password: values.password, nombre: values.nombre, apellidos: values.apellido },
      {
        onSuccess: () => setShowCrear(false),
        onError: (err) => setApiError(errDetail(err) ?? "No se pudo crear el usuario."),
      }
    );
  }

  function handleEditar(values: EditUsuarioForm) {
    if (!editingId) return;
    setApiError(null);
    updateMutation.mutate(
      { id: editingId, payload: { nombre: values.nombre, apellidos: values.apellido } },
      {
        onSuccess: () => { setEditingId(null); setEditDefaults(null); },
        onError: (err) => setApiError(errDetail(err) ?? "No se pudo actualizar el usuario."),
      }
    );
  }

  function abrirEditar(id: string) {
    setShowCrear(false); setApiError(null); setEditDefaults(null);
    setEditingId((prev) => (prev === id ? null : id));
  }

  const editandoUsuario = data?.find((u) => u.id === editingId);

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Usuarios</h1>
        <button
          onClick={() => { setShowCrear((v) => !v); setApiError(null); setEditingId(null); }}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          {showCrear ? "Cancelar" : "Nuevo usuario"}
        </button>
      </div>

      {showCrear && (
        <CrearUsuarioForm onSubmit={handleCrear} onCancel={() => setShowCrear(false)}
          isPending={createMutation.isPending} error={apiError} />
      )}

      {editingId && loadingDetalle && (
        <p className="text-sm text-neutral-400 mb-4">Cargando datos...</p>
      )}

      {editingId && !loadingDetalle && editDefaults && (
        <div>
          <p className="text-xs text-neutral-500 mb-2">
            Editando:{" "}
            {editandoUsuario
              ? [editandoUsuario.apellidos, editandoUsuario.nombre].filter(Boolean).join(", ") || editandoUsuario.email
              : "..."}
          </p>
          <EditarUsuarioForm usuario={editDefaults} onSubmit={handleEditar}
            onCancel={() => setEditingId(null)} isPending={updateMutation.isPending} error={apiError} />
        </div>
      )}

      <div className="flex gap-4 mb-4">
        <input value={search} onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por nombre o email..."
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm flex-1" />
        <select value={estadoFiltro}
          onChange={(e) => setEstadoFiltro(e.target.value as "" | "activo" | "inactivo")}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm">
          <option value="">Todos los estados</option>
          <option value="activo">Activo</option>
          <option value="inactivo">Inactivo</option>
        </select>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando usuarios...</p>}
      {!isLoading && (!data || data.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay usuarios que coincidan con los filtros.</p>
      )}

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
            {data.map((u) => (
              <tr key={u.id} className={`hover:bg-neutral-50 ${editingId === u.id ? "bg-blue-50" : ""}`}>
                <td className="px-4 py-3 font-medium">
                  {[u.apellidos, u.nombre].filter(Boolean).join(", ") || "—"}
                </td>
                <td className="px-4 py-3 text-neutral-500">{u.email}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${u.estado === "activo" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"}`}>
                    {u.estado}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {u.facturador && (
                    <span className="px-2 py-0.5 bg-purple-100 text-purple-700 rounded-full text-xs font-medium">factura</span>
                  )}
                </td>
                <td className="px-4 py-3 flex gap-3 flex-wrap">
                  <button onClick={() => abrirEditar(u.id)}
                    className={`text-xs hover:underline ${editingId === u.id ? "text-blue-600 font-medium" : "text-blue-500"}`}>
                    {editingId === u.id ? "Cerrar" : "Editar"}
                  </button>
                  <button onClick={() => updateEstadoMutation.mutate({ id: u.id, estado: u.estado === "activo" ? "inactivo" : "activo" })}
                    disabled={updateEstadoMutation.isPending}
                    className="text-xs text-neutral-500 hover:underline disabled:opacity-50">
                    {u.estado === "activo" ? "Desactivar" : "Activar"}
                  </button>
                  <button onClick={() => updateFacturadorMutation.mutate({ id: u.id, facturador: !(u.facturador ?? false) })}
                    disabled={updateFacturadorMutation.isPending}
                    className={`text-xs hover:underline disabled:opacity-50 ${u.facturador ? "text-purple-600" : "text-neutral-400"}`}>
                    {u.facturador ? "Quitar factura" : "Activar factura"}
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
