/** ISO instant → value for <input type="datetime-local">, in the viewer's time zone. */
export function aInputLocal(iso: string): string {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

/** Fecha y hora en 24 h: el formato por defecto de es-AR da "07:28" a las 19:28, sin "p. m.". */
export function fechaHora(iso: string): string {
  return new Date(iso).toLocaleString("es-AR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
}
