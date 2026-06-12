import { useState, useEffect } from "react";
import {
  useUsuariosAdmin,
  useUsuarioAdminById,
  useUpdateUsuarioEstado,
  useUpdateUsuarioFacturador,
  useCreateUsuario,
  useUpdateUsuario,
} from "../hooks/useAdmin";

interface NuevoUsuarioForm {
  email: string;
  password: string;
  nombre: string;
  apellidos: string;
  regional: string;
  legajo: string;
  facturador: boolean;
}

interface EditUsuarioForm {
  nombre: string;
  apellidos: string;
  regional: string;
  legajo: string;
  legajo_profesional: string;
  banco: string;
  cbu: string;
  alias_cbu: string;
  cuil: string;
  dni: string;
  facturador: boolean;
}

const NUEVO_FORM_INICIAL: NuevoUsuarioForm = {
  email: "", password: "", nombre: "", apellidos: "",
  regional: "", legajo: "", facturador: false,
};

const EDIT_FORM_VACIO: EditUsuarioForm = {
  nombre: "", apellidos: "", regional: "", legajo: "",
  legajo_profesional: "", banco: "", cbu: "", alias_cbu: "",
  cuil: "", dni: "", facturador: false,
};

export function UsuariosPage() {
  const [search, setSearch] = useState("");
  const [estadoFiltro, setEstadoFiltro] = useState<"" | "activo" | "inactivo">("");
  const [showCrear, setShowCrear] = useState(false);
  const [nuevoForm, setNuevoForm] = useState<NuevoUsuarioForm>(NUEVO_FORM_INICIAL);
  const [nuevoError, setNuevoError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editForm, setEditForm] = useState<EditUsuarioForm>(EDIT_FORM_VACIO);
  const [editError, setEditError] = useState<string | null>(null);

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
      setEditForm({
        nombre: usuarioDetalle.nombre ?? "",
        apellidos: usuarioDetalle.apellidos ?? "",
        regional: usuarioDetalle.regional ?? "",
        legajo: usuarioDetalle.legajo ?? "",
        legajo_profesional: usuarioDetalle.legajo_profesional ?? "",
        banco: usuarioDetalle.banco ?? "",
        cbu: usuarioDetalle.cbu ?? "",
        alias_cbu: usuarioDetalle.alias_cbu ?? "",
        cuil: usuarioDetalle.cuil ?? "",
        dni: usuarioDetalle.dni ?? "",
        facturador: usuarioDetalle.facturador,
      });
    }
  }, [usuarioDetalle]);

  function toggleEstado(id: string, estadoActual: "activo" | "inactivo") {
    updateEstadoMutation.mutate({ id, estado: estadoActual === "activo" ? "inactivo" : "activo" });
  }

  function toggleFacturador(id: string, actual: boolean) {
    updateFacturadorMutation.mutate({ id, facturador: !actual });
  }

  function handleNuevoField(e: React.ChangeEvent<HTMLInputElement>) {
    const { name, value, type, checked } = e.target;
    setNuevoForm((p) => ({ ...p, [name]: type === "checkbox" ? checked : value }));
  }

  function handleEditField(e: React.ChangeEvent<HTMLInputElement>) {
    const { name, value, type, checked } = e.target;
    setEditForm((p) => ({ ...p, [name]: type === "checkbox" ? checked : value }));
  }

  function handleCrear(e: React.FormEvent) {
    e.preventDefault();
    setNuevoError(null);
    if (!nuevoForm.email || !nuevoForm.password) {
      setNuevoError("Email y contraseña son obligatorios.");
      return;
    }
    createMutation.mutate(
      {
        email: nuevoForm.email,
        password: nuevoForm.password,
        ...(nuevoForm.nombre ? { nombre: nuevoForm.nombre } : {}),
        ...(nuevoForm.apellidos ? { apellidos: nuevoForm.apellidos } : {}),
        ...(nuevoForm.regional ? { regional: nuevoForm.regional } : {}),
        ...(nuevoForm.legajo ? { legajo: nuevoForm.legajo } : {}),
        facturador: nuevoForm.facturador,
      },
      {
        onSuccess: () => { setNuevoForm(NUEVO_FORM_INICIAL); setShowCrear(false); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setNuevoError(detail ?? "No se pudo crear el usuario.");
        },
      }
    );
  }

  function handleEditar(e: React.FormEvent) {
    e.preventDefault();
    if (!editingId) return;
    setEditError(null);
    const payload = Object.fromEntries(
      Object.entries(editForm).filter(([, v]) => v !== "" && v !== null)
    ) as Record<string, string | boolean>;
    updateMutation.mutate(
      { id: editingId, payload },
      {
        onSuccess: () => { setEditingId(null); setEditForm(EDIT_FORM_VACIO); },
        onError: (err: unknown) => {
          const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
          setEditError(detail ?? "No se pudo actualizar el usuario.");
        },
      }
    );
  }

  function abrirEditar(id: string) {
    setShowCrear(false);
    setEditError(null);
    setEditingId((prev) => (prev === id ? null : id));
  }

  const editandoUsuario = data?.find((u) => u.id === editingId);

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Usuarios</h1>
        <button
          onClick={() => { setShowCrear((v) => !v); setNuevoError(null); setEditingId(null); }}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          {showCrear ? "Cancelar" : "Nuevo usuario"}
        </button>
      </div>

      {/* Formulario: Crear */}
      {showCrear && (
        <form onSubmit={handleCrear} className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nuevo usuario</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Email *</label>
              <input name="email" value={nuevoForm.email} onChange={handleNuevoField} type="email" required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Contraseña *</label>
              <input name="password" value={nuevoForm.password} onChange={handleNuevoField} type="password" required
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
              <input name="nombre" value={nuevoForm.nombre} onChange={handleNuevoField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Apellidos</label>
              <input name="apellidos" value={nuevoForm.apellidos} onChange={handleNuevoField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Regional</label>
              <input name="regional" value={nuevoForm.regional} onChange={handleNuevoField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo</label>
              <input name="legajo" value={nuevoForm.legajo} onChange={handleNuevoField}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div className="col-span-2 flex items-center gap-2">
              <input name="facturador" id="nuevo-facturador" type="checkbox"
                checked={nuevoForm.facturador} onChange={handleNuevoField}
                className="h-4 w-4 rounded border-neutral-300" />
              <label htmlFor="nuevo-facturador" className="text-sm text-neutral-700">
                Facturador (emite facturas en lugar de recibir liquidación)
              </label>
            </div>
          </div>
          {nuevoError && <p className="mt-3 text-sm text-red-600">{nuevoError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? "Creando..." : "Crear usuario"}
            </button>
          </div>
        </form>
      )}

      {/* Formulario: Editar */}
      {editingId && (
        <form onSubmit={handleEditar} className="border border-blue-200 rounded-lg p-4 mb-6 bg-blue-50">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-neutral-700">
              Editando: {editandoUsuario ? [editandoUsuario.apellidos, editandoUsuario.nombre].filter(Boolean).join(", ") || editandoUsuario.email : "..."}
            </h2>
            <button type="button" onClick={() => setEditingId(null)}
              className="text-xs text-neutral-500 hover:underline">Cancelar</button>
          </div>
          {loadingDetalle ? (
            <p className="text-sm text-neutral-400">Cargando datos...</p>
          ) : (
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
                <input name="nombre" value={editForm.nombre} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Apellidos</label>
                <input name="apellidos" value={editForm.apellidos} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Regional</label>
                <input name="regional" value={editForm.regional} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo</label>
                <input name="legajo" value={editForm.legajo} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Legajo profesional</label>
                <input name="legajo_profesional" value={editForm.legajo_profesional} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Banco</label>
                <input name="banco" value={editForm.banco} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">CBU</label>
                <input name="cbu" value={editForm.cbu} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">Alias CBU</label>
                <input name="alias_cbu" value={editForm.alias_cbu} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">CUIL</label>
                <input name="cuil" value={editForm.cuil} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-1">DNI</label>
                <input name="dni" value={editForm.dni} onChange={handleEditField}
                  className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white" />
              </div>
              <div className="col-span-2 flex items-center gap-2">
                <input name="facturador" id="edit-facturador" type="checkbox"
                  checked={editForm.facturador} onChange={handleEditField}
                  className="h-4 w-4 rounded border-neutral-300" />
                <label htmlFor="edit-facturador" className="text-sm text-neutral-700">
                  Facturador
                </label>
              </div>
            </div>
          )}
          {editError && <p className="mt-3 text-sm text-red-600">{editError}</p>}
          <div className="mt-4">
            <button type="submit" disabled={updateMutation.isPending || loadingDetalle}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {updateMutation.isPending ? "Guardando..." : "Guardar cambios"}
            </button>
          </div>
        </form>
      )}

      {/* Filtros */}
      <div className="flex gap-4 mb-4">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por nombre o email..."
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm flex-1"
        />
        <select
          value={estadoFiltro}
          onChange={(e) => setEstadoFiltro(e.target.value as "" | "activo" | "inactivo")}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        >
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
            {data.map((usuario) => (
              <tr key={usuario.id} className={`hover:bg-neutral-50 ${editingId === usuario.id ? "bg-blue-50" : ""}`}>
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
                <td className="px-4 py-3 flex gap-3 flex-wrap">
                  <button
                    onClick={() => abrirEditar(usuario.id)}
                    className={`text-xs hover:underline ${editingId === usuario.id ? "text-blue-600 font-medium" : "text-blue-500"}`}
                  >
                    {editingId === usuario.id ? "Cerrar" : "Editar"}
                  </button>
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
