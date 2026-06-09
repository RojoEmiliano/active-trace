/**
 * SC-04 — MonitorSeguimientoPage tests
 *
 * TDD cycle:
 *   SC-04.1: renders KPI cards with data from API
 *   SC-04.2: renders table of ultimas_calificaciones
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderComisionPage } from "./renderComisionPage";
import { MonitorSeguimientoPage } from "../pages/MonitorSeguimientoPage";

// ---------------------------------------------------------------------------
// SC-04.1: KPI cards render
// ---------------------------------------------------------------------------

describe("MonitorSeguimientoPage — happy path", () => {
  it("renders KPI cards with importaciones and comunicaciones metrics", async () => {
    renderComisionPage(MonitorSeguimientoPage, { path: "monitor" });

    await waitFor(() => {
      // total_importaciones = 5 (can appear in KPI + table calificaciones)
      expect(screen.getAllByText("5").length).toBeGreaterThanOrEqual(1);
    });

    // total_comunicaciones_enviadas = 12
    expect(screen.getByText("12")).toBeInTheDocument();
  });

  it("renders ultimas_calificaciones table with alumno names and actividades", async () => {
    renderComisionPage(MonitorSeguimientoPage, { path: "monitor" });

    await waitFor(() => {
      expect(screen.getByText("Ana García")).toBeInTheDocument();
    });

    expect(screen.getByText("Bruno López")).toBeInTheDocument();
    expect(screen.getByText("TP1")).toBeInTheDocument();
    expect(screen.getByText("Parcial 1")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// SC-04.2: Error and empty states
// ---------------------------------------------------------------------------

describe("MonitorSeguimientoPage — error", () => {
  it("shows error message with retry button when API fails", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/metricas/docente", () =>
        HttpResponse.json({ detail: "Server error" }, { status: 500 })
      )
    );

    renderComisionPage(MonitorSeguimientoPage, { path: "monitor" });

    await waitFor(() => {
      expect(
        screen.getByText(/error al cargar las métricas/i)
      ).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /reintentar/i })
    ).toBeInTheDocument();
  });

  it("shows empty state message when ultimas_calificaciones is empty", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/metricas/docente", () =>
        HttpResponse.json({
          total_importaciones: 0,
          total_comunicaciones_enviadas: 0,
          ultima_importacion: null,
          ultimas_calificaciones: [],
        })
      )
    );

    renderComisionPage(MonitorSeguimientoPage, { path: "monitor" });

    await waitFor(() => {
      expect(
        screen.getByText(/no hay calificaciones registradas/i)
      ).toBeInTheDocument();
    });
  });
});
