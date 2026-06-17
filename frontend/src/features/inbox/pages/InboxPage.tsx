import { useEffect, useRef, useState } from "react";
import { useSession } from "@/features/auth/hooks/useSession";
import { useUsuariosAdmin } from "@/shared/hooks";
import {
  useHilosQuery,
  useCreateHilo,
  useReplyMensaje,
  useMarcarLeido,
} from "../hooks/useInbox";
import type { HiloData, MensajeData } from "../services/inboxService";

function formatFecha(iso: string): string {
  return new Date(iso).toLocaleString("es-AR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

function buildNombreMap(
  usuarios: { id: string; nombre: string | null; apellidos: string | null; email: string }[] | undefined
): Map<string, string> {
  const map = new Map<string, string>();
  for (const u of usuarios ?? []) {
    const nombre = [u.nombre, u.apellidos].filter(Boolean).join(" ") || u.email;
    map.set(u.id, nombre);
  }
  return map;
}

function autorLabel(autorId: string, userId: string, nombreMap: Map<string, string>): string {
  if (autorId === userId) return "Yo";
  return nombreMap.get(autorId) ?? autorId.slice(0, 8) + "…";
}

// ---------------------------------------------------------------------------
// Panel de conversación
// ---------------------------------------------------------------------------

interface ConversacionProps {
  hilo: HiloData;
  userId: string;
  nombreMap: Map<string, string>;
  onReply: (cuerpo: string) => void;
  isReplying: boolean;
}

function Conversacion({ hilo, userId, nombreMap, onReply, isReplying }: ConversacionProps) {
  const [texto, setTexto] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [hilo.mensajes.length]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!texto.trim()) return;
    onReply(texto.trim());
    setTexto("");
  }

  return (
    <div className="flex flex-col h-full">
      <div className="px-5 py-3 border-b border-neutral-200">
        <h2 className="text-sm font-semibold text-neutral-800">{hilo.asunto}</h2>
        <p className="text-xs text-neutral-400 mt-0.5">
          Creado {formatFecha(hilo.created_at)}
          {hilo.cerrado && (
            <span className="ml-2 inline-block bg-neutral-200 text-neutral-500 text-xs px-2 py-0.5 rounded-full">
              Cerrado
            </span>
          )}
        </p>
      </div>

      <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
        {hilo.mensajes.map((m) => (
          <MensajeBurbuja key={m.id} mensaje={m} userId={userId} nombreMap={nombreMap} />
        ))}
        <div ref={bottomRef} />
      </div>

      {!hilo.cerrado && (
        <form onSubmit={handleSubmit} className="px-5 py-3 border-t border-neutral-200 flex gap-2">
          <textarea
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            rows={2}
            placeholder="Escribí tu respuesta..."
            className="flex-1 border border-neutral-300 rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e as unknown as React.FormEvent);
              }
            }}
          />
          <button
            type="submit"
            disabled={isReplying || !texto.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 self-end"
          >
            {isReplying ? "..." : "Enviar"}
          </button>
        </form>
      )}
    </div>
  );
}

function MensajeBurbuja({
  mensaje,
  userId,
  nombreMap,
}: {
  mensaje: MensajeData;
  userId: string;
  nombreMap: Map<string, string>;
}) {
  const esMio = mensaje.autor_id === userId;
  return (
    <div className={`flex ${esMio ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[70%] rounded-xl px-4 py-2.5 text-sm ${
          esMio
            ? "bg-blue-600 text-white"
            : "bg-neutral-100 text-neutral-800"
        }`}
      >
        <p className={`text-xs font-medium mb-1 ${esMio ? "text-blue-200" : "text-neutral-500"}`}>
          {autorLabel(mensaje.autor_id, userId, nombreMap)}
        </p>
        <p className="whitespace-pre-wrap">{mensaje.cuerpo}</p>
        <p className={`text-xs mt-1 text-right ${esMio ? "text-blue-300" : "text-neutral-400"}`}>
          {formatFecha(mensaje.created_at)}
          {esMio && mensaje.leido_at && " · Leído"}
        </p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Formulario nuevo hilo
// ---------------------------------------------------------------------------

interface DestinatarioChip {
  id: string;
  label: string;
}

interface NuevoHiloFormProps {
  userId: string;
  puedeVerUsuarios: boolean;
  onCrear: (asunto: string, cuerpo: string, destinatarios: string[]) => void;
  isCreating: boolean;
  onCancelar: () => void;
}

function NuevoHiloForm({
  userId,
  puedeVerUsuarios,
  onCrear,
  isCreating,
  onCancelar,
}: NuevoHiloFormProps) {
  const [asunto, setAsunto] = useState("");
  const [cuerpo, setCuerpo] = useState("");
  const [chips, setChips] = useState<DestinatarioChip[]>([]);
  const [busqueda, setBusqueda] = useState("");
  const [debouncedBusqueda, setDebouncedBusqueda] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedBusqueda(busqueda.trim()), 300);
    return () => clearTimeout(t);
  }, [busqueda]);

  const { data: resultados, isFetching } = useUsuariosAdmin(
    { search: debouncedBusqueda },
    puedeVerUsuarios && debouncedBusqueda.length >= 2
  );

  const sugerencias = (resultados ?? []).filter(
    (u) => u.id !== userId && !chips.find((c) => c.id === u.id)
  );

  function addChip(u: { id: string; nombre: string | null; apellidos: string | null; email: string }) {
    const label = [u.apellidos, u.nombre].filter(Boolean).join(", ") || u.email;
    setChips((prev) => [...prev, { id: u.id, label }]);
    setBusqueda("");
  }

  function removeChip(id: string) {
    setChips((prev) => prev.filter((c) => c.id !== id));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!asunto.trim() || !cuerpo.trim()) {
      setError("El asunto y el mensaje son obligatorios.");
      return;
    }
    if (chips.length === 0) {
      setError("Seleccioná al menos un destinatario.");
      return;
    }
    onCrear(asunto.trim(), cuerpo.trim(), chips.map((c) => c.id));
  }

  return (
    <form onSubmit={handleSubmit} className="p-5 space-y-4">
      <h2 className="text-sm font-semibold text-neutral-700">Nuevo hilo</h2>

      <div>
        <label className="block text-sm font-medium text-neutral-700 mb-1">Asunto *</label>
        <input
          value={asunto}
          onChange={(e) => setAsunto(e.target.value)}
          placeholder="Ej: Consulta sobre guardia"
          className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-neutral-700 mb-1">Mensaje *</label>
        <textarea
          value={cuerpo}
          onChange={(e) => setCuerpo(e.target.value)}
          rows={3}
          placeholder="Escribí el primer mensaje..."
          className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-neutral-700 mb-1">Destinatarios *</label>

        {chips.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {chips.map((c) => (
              <span
                key={c.id}
                className="inline-flex items-center gap-1 bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded-full"
              >
                {c.label}
                <button
                  type="button"
                  onClick={() => removeChip(c.id)}
                  className="hover:text-blue-600 font-bold leading-none"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}

        {puedeVerUsuarios ? (
          <div className="relative">
            <input
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar por nombre o apellido..."
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            {debouncedBusqueda.length >= 2 && (
              <div className="absolute z-10 w-full mt-1 bg-white border border-neutral-200 rounded-lg shadow-lg max-h-44 overflow-y-auto divide-y divide-neutral-100">
                {isFetching && (
                  <p className="text-xs text-neutral-400 px-3 py-2">Buscando...</p>
                )}
                {!isFetching && sugerencias.length === 0 && (
                  <p className="text-xs text-neutral-400 px-3 py-2">Sin resultados para "{debouncedBusqueda}".</p>
                )}
                {sugerencias.map((u) => (
                  <button
                    key={u.id}
                    type="button"
                    onClick={() => addChip(u)}
                    className="w-full text-left px-3 py-2 text-sm hover:bg-neutral-50 flex flex-col"
                  >
                    <span className="font-medium text-neutral-800">
                      {[u.apellidos, u.nombre].filter(Boolean).join(", ") || u.email}
                    </span>
                    <span className="text-xs text-neutral-400">{u.email}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-neutral-400">No tenés permisos para buscar usuarios.</p>
        )}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="flex gap-2">
        <button
          type="submit"
          disabled={isCreating}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
        >
          {isCreating ? "Enviando..." : "Enviar"}
        </button>
        <button
          type="button"
          onClick={onCancelar}
          className="px-4 py-2 border border-neutral-300 rounded-lg text-sm text-neutral-600 hover:bg-neutral-50"
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}

// ---------------------------------------------------------------------------
// Página principal
// ---------------------------------------------------------------------------

export function InboxPage() {
  const { user, permissions } = useSession();
  const userId = user?.id ?? "";
  const puedeVerUsuarios = ["usuarios:gestionar", "facturas:gestionar", "liquidaciones:operar", "equipos:asignar"].some(
    (p) => permissions.includes(p)
  );

  const { data: usuarios } = useUsuariosAdmin(undefined, puedeVerUsuarios);
  const nombreMap = buildNombreMap(usuarios);

  const { data: hilos, isLoading, refetch } = useHilosQuery();
  const createHilo = useCreateHilo();
  const replyMensaje = useReplyMensaje();
  const marcarLeido = useMarcarLeido();

  const [hiloSeleccionadoId, setHiloSeleccionadoId] = useState<string | null>(null);
  const [showNuevoHilo, setShowNuevoHilo] = useState(false);

  const hiloSeleccionado = hilos?.find((h) => h.id === hiloSeleccionadoId) ?? null;

  // Marcar mensajes no leídos al seleccionar un hilo
  useEffect(() => {
    if (!hiloSeleccionado) return;
    const noLeidos = hiloSeleccionado.mensajes.filter(
      (m) => m.leido_at === null && m.autor_id !== userId
    );
    noLeidos.forEach((m) => {
      marcarLeido.mutate({ hiloId: hiloSeleccionado.id, mensajeId: m.id });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hiloSeleccionadoId]);

  function handleSelectHilo(id: string) {
    setHiloSeleccionadoId(id);
    setShowNuevoHilo(false);
  }

  function handleReply(cuerpo: string) {
    if (!hiloSeleccionado) return;
    replyMensaje.mutate({ hiloId: hiloSeleccionado.id, cuerpo });
  }

  function handleCrearHilo(asunto: string, cuerpo: string, destinatarios: string[]) {
    createHilo.mutate(
      { asunto, cuerpo, destinatarios },
      {
        onSuccess: (hilo) => {
          setShowNuevoHilo(false);
          setHiloSeleccionadoId(hilo.id);
        },
      }
    );
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] border border-neutral-200 rounded-xl overflow-hidden bg-white">
      {/* Panel izquierdo — lista de hilos */}
      <div className="w-64 flex-shrink-0 flex flex-col border-r border-neutral-200">
        <div className="flex items-center justify-between px-4 py-3 border-b border-neutral-200">
          <h1 className="text-sm font-semibold text-neutral-800">Inbox</h1>
          <div className="flex gap-1">
            <button
              onClick={() => refetch()}
              title="Actualizar"
              className="p-1.5 rounded-lg text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600 text-xs"
            >
              ↻
            </button>
            <button
              onClick={() => { setShowNuevoHilo(true); setHiloSeleccionadoId(null); }}
              title="Nuevo hilo"
              className="p-1.5 rounded-lg text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600 text-xs font-bold"
            >
              +
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto">
          {isLoading && (
            <p className="text-xs text-neutral-400 p-4 text-center">Cargando...</p>
          )}
          {!isLoading && (hilos ?? []).length === 0 && (
            <p className="text-xs text-neutral-400 p-4 text-center">
              No hay mensajes en tu bandeja.
            </p>
          )}
          {(hilos ?? []).map((h) => (
            <HiloItem
              key={h.id}
              hilo={h}
              seleccionado={h.id === hiloSeleccionadoId}
              onClick={() => handleSelectHilo(h.id)}
            />
          ))}
        </div>
      </div>

      {/* Panel derecho — conversación o formulario */}
      <div className="flex-1 min-w-0">
        {showNuevoHilo && (
          <NuevoHiloForm
            userId={userId}
            puedeVerUsuarios={puedeVerUsuarios}
            onCrear={handleCrearHilo}
            isCreating={createHilo.isPending}
            onCancelar={() => setShowNuevoHilo(false)}
          />
        )}

        {!showNuevoHilo && hiloSeleccionado && (
          <Conversacion
            hilo={hiloSeleccionado}
            userId={userId}
            nombreMap={nombreMap}
            onReply={handleReply}
            isReplying={replyMensaje.isPending}
          />
        )}

        {!showNuevoHilo && !hiloSeleccionado && (
          <div className="flex items-center justify-center h-full text-sm text-neutral-400">
            Seleccioná un hilo o creá uno nuevo.
          </div>
        )}
      </div>
    </div>
  );
}

function HiloItem({
  hilo,
  seleccionado,
  onClick,
}: {
  hilo: HiloData;
  seleccionado: boolean;
  onClick: () => void;
}) {
  const ultimo = hilo.mensajes.at(-1);
  return (
    <button
      onClick={onClick}
      className={`w-full text-left px-4 py-3 border-b border-neutral-100 hover:bg-neutral-50 transition-colors ${
        seleccionado ? "bg-blue-50" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-1">
        <p className={`text-xs font-medium truncate ${seleccionado ? "text-blue-700" : "text-neutral-700"}`}>
          {hilo.asunto}
        </p>
        {hilo.no_leidos > 0 && (
          <span className="flex-shrink-0 bg-blue-600 text-white text-xs font-bold rounded-full w-4 h-4 flex items-center justify-center">
            {hilo.no_leidos > 9 ? "9+" : hilo.no_leidos}
          </span>
        )}
      </div>
      {ultimo && (
        <p className="text-xs text-neutral-400 mt-0.5 truncate">{ultimo.cuerpo}</p>
      )}
      <p className="text-xs text-neutral-300 mt-0.5">
        {ultimo ? formatFecha(ultimo.created_at) : formatFecha(hilo.created_at)}
      </p>
    </button>
  );
}
