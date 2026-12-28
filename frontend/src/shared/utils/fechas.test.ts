import { describe, expect, it } from "vitest";
import { fechaHora } from "./fechas";

describe("fechaHora", () => {
  it("distingue la tarde de la mañana", () => {
    expect(fechaHora(new Date(2026, 11, 28, 19, 28, 9).toISOString())).toBe("28/12/2026, 19:28");
    expect(fechaHora(new Date(2026, 11, 28, 7, 28, 9).toISOString())).toBe("28/12/2026, 07:28");
  });

  it("muestra la medianoche como 00", () => {
    expect(fechaHora(new Date(2026, 11, 28, 0, 5).toISOString())).toBe("28/12/2026, 00:05");
  });
});
