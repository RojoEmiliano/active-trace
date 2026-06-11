/**
 * FacturasPage tests
 *
 * TDD cycle:
 *   F-F01: renders facturas con badge estado pendiente
 *   F-F02: loading state
 *   F-F03: muestra acción "Marcar abonada" solo para facturas pendientes
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderFinanzasPage } from "./renderFinanzasPage";
import { FacturasPage } from "../pages/FacturasPage";

describe("FacturasPage — tabla", () => {
  it("renders facturas devueltas por la API", async () => {
    renderFinanzasPage(FacturasPage, { path: "liquidaciones/facturas" });

    await waitFor(() => {
      expect(screen.getByText("Factura mayo 2026")).toBeInTheDocument();
    });
  });

  it("muestra badge 'pendiente' para facturas no abonadas", async () => {
    renderFinanzasPage(FacturasPage, { path: "liquidaciones/facturas" });

    await waitFor(() => {
      expect(screen.getByText("pendiente")).toBeInTheDocument();
    });
  });

  it("muestra acción 'Marcar abonada' solo para facturas pendientes", async () => {
    renderFinanzasPage(FacturasPage, { path: "liquidaciones/facturas" });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /marcar abonada/i })).toBeInTheDocument();
    });
  });
});

describe("FacturasPage — loading", () => {
  it("muestra 'Cargando facturas' mientras carga", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/facturas", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderFinanzasPage(FacturasPage, { path: "liquidaciones/facturas" });

    expect(screen.getByText(/cargando facturas/i)).toBeInTheDocument();
  });
});

describe("FacturasPage — badge abonada", () => {
  it("muestra badge 'abonada' en verde cuando el estado es abonada", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/facturas", () => {
        return HttpResponse.json([
          { id: "f10", tenant_id: "t1", usuario_id: "u3", periodo: "2026-04", detalle: "Factura abonada", referencia_archivo: null, tamano_kb: null, monto: 30000, estado: "abonada", abonada_at: "2026-04-30T00:00:00Z", created_at: "2026-04-01T00:00:00Z" },
        ]);
      })
    );

    renderFinanzasPage(FacturasPage, { path: "liquidaciones/facturas" });

    await waitFor(() => {
      expect(screen.getByText("abonada")).toBeInTheDocument();
    });

    // sin botón marcar abonada para facturas ya abonadas
    expect(screen.queryByRole("button", { name: /marcar abonada/i })).not.toBeInTheDocument();
  });
});
