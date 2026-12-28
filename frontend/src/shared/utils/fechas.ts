/** ISO instant → value for <input type="datetime-local">, in the viewer's time zone. */
export function aInputLocal(iso: string): string {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
