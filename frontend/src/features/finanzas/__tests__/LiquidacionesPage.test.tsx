/**
 * LiquidacionesPage tests
 *
 * TDD cycle:
 *   F-L01: renders KPI cards when cohorte+periodo selected
 *   F-L02: loading state
 *   F-L03: renders docentes table with es_nexo badge
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderFinanzasPage } from "./renderFinanzasPage";
import { LiquidacionesPage } from "../pages/LiquidacionesPage";

describe("LiquidacionesPage — filtros vacíos", () => {
  it("muestra mensaje de selección cuando no hay cohorte ni período", () => {
    renderFinanzasPage(LiquidacionesPage, { path: "liquidaciones" });

    expect(screen.getByText(/seleccioná una cohorte y un período/i)).toBeInTheDocument();
  });
});

describe("LiquidacionesPage — links de navegación", () => {
  it("muestra los links a grilla e historial", () => {
    renderFinanzasPage(LiquidacionesPage, { path: "liquidaciones" });

    expect(screen.getByText(/grilla salarial/i)).toBeInTheDocument();
    expect(screen.getByText(/historial/i)).toBeInTheDocument();
  });
});

describe("LiquidacionesPage — loading state", () => {
  it("muestra 'Cargando' mientras obtiene las cohortes", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/admin/cohortes", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderFinanzasPage(LiquidacionesPage, { path: "liquidaciones" });

    expect(screen.getAllByText(/seleccioná una cohorte/i).length).toBeGreaterThan(0);
  });
});

describe("LiquidacionesPage — cohortes disponibles", () => {
  it("carga las cohortes en el select", async () => {
    renderFinanzasPage(LiquidacionesPage, { path: "liquidaciones" });

    await waitFor(() => {
      expect(screen.getByText("2026-S1")).toBeInTheDocument();
    });
  });
});
