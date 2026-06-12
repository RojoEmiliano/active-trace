import { useState } from "react";
import { useUsuariosAdmin, useUpdateUsuarioEstado, useUpdateUsuarioFacturador } from "../hooks/useAdmin";

export function UsuariosPage() {
  const [search, setSearch] = useState("");
  const [estado, setEstado] = useState<"" | "activo" | "inactivo">("");

  const filtros = {
    ...(search ? { search } : {}),
    ...(estado ? { estado } : {}),
  };

  const { data, isLoading } = useUsuariosAdmin(filtros);
  const updateEstadoMutation = useUpdateUsuarioEstado();
  const updateFacturadorMutation = useUpdateUsuarioFacturador();

  function toggleEstado(id: string, estadoActual: "activo" | "inactivo") {
    const nuevoEstado = estadoActual === "activo" ? "inactivo" : "activo";
    updateEstadoMutation.mutate({ id, estado: nuevoEstado });
  }

  function toggleFacturador(id: string, actual: boolean) {
    updateFacturadorMutation.mutate({ id, facturador: !actual });
  }

  return (
    <div className="max-w-4xl">
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Usuarios</h1>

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
