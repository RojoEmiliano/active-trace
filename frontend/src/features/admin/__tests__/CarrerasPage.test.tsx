/**
 * CarrerasPage tests
 *
 * TDD cycle:
 *   A-C01: renders carreras de la API
 *   A-C02: loading state
 *   A-C03: error — lista vacía
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderAdminPage } from "./renderAdminPage";
import { CarrerasPage } from "../pages/CarrerasPage";

describe("CarrerasPage — tabla", () => {
  it("renders las carreras devueltas por la API", async () => {
    renderAdminPage(CarrerasPage, { path: "admin/carreras" });

    await waitFor(() => {
      expect(screen.getByText("Ingeniería Informática")).toBeInTheDocument();
    });

    expect(screen.getByText("Tecnicatura en Programación")).toBeInTheDocument();
  });

  it("muestra badge de estado 'Activa'", async () => {
    renderAdminPage(CarrerasPage, { path: "admin/carreras" });

    await waitFor(() => {
      expect(screen.getAllByText("Activa").length).toBeGreaterThan(0);
    });
  });

  it("muestra el código de carrera", async () => {
    renderAdminPage(CarrerasPage, { path: "admin/carreras" });

    await waitFor(() => {
      expect(screen.getByText("ING-INF")).toBeInTheDocument();
    });
  });
});

describe("CarrerasPage — loading", () => {
  it("muestra 'Cargando carreras' mientras carga", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/admin/carreras", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderAdminPage(CarrerasPage, { path: "admin/carreras" });

    expect(screen.getByText(/cargando carreras/i)).toBeInTheDocument();
  });
});

describe("CarrerasPage — vacío", () => {
  it("muestra mensaje cuando no hay carreras", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/admin/carreras", () => {
        return HttpResponse.json([]);
      })
    );

    renderAdminPage(CarrerasPage, { path: "admin/carreras" });

    await waitFor(() => {
      expect(screen.getByText(/no hay carreras registradas/i)).toBeInTheDocument();
    });
  });
});
