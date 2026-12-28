/**
 * shared/utils/payload.ts — Turns form values into what the API accepts.
 *
 * An empty optional input is "" in a form, and the API rejects "" as a date or an id.
 */
type Vaciable<T> = { [K in keyof T]: T[K] | null };

/** For a create: leaves empty fields out. */
export function sinVacios<T extends object>(values: T): T {
  return Object.fromEntries(
    Object.entries(values).filter(([, v]) => v !== "" && v !== undefined)
  ) as T;
}

/** For an update: an emptied field is cleared with null. */
export function vaciosANull<T extends object>(values: T): Vaciable<T> {
  return Object.fromEntries(
    Object.entries(values).map(([k, v]) => [k, v === "" ? null : v])
  ) as Vaciable<T>;
}
