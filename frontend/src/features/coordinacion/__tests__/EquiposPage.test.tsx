/**
 * SC-C01 — EquiposPage tests
 *
 * TDD cycle:
 *   SC-C01.1: renders the asignaciones list returned by the API
 *   SC-C01.2: shows loading state while fetching
 *   SC-C01.3: shows error + retry button when API fails
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { EquiposPage } from "../equipos/pages/EquiposPage";

describe("EquiposPage — happy path", () => {
  it("renders the asignaciones returned by the API", async () => {
    renderCoordinacionPage(EquiposPage, { path: "equipos" });

    await waitFor(() => {
      expect(screen.getByText(/Apellido1/)).toBeInTheDocument();
    });

    expect(screen.getByText("r1")).toBeInTheDocument();
    expect(screen.getByText("m1")).toBeInTheDocument();
  });

  it("shows 'vigente' badge for active asignaciones", async () => {
    renderCoordinacionPage(EquiposPage, { path: "equipos" });

    await waitFor(() => {
      expect(screen.getAllByText("vigente").length).toBeGreaterThan(0);
    });
  });
});

describe("EquiposPage — loading", () => {
  it("shows loading indicator while data is being fetched", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/equipos/", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderCoordinacionPage(EquiposPage, { path: "equipos" });

    expect(screen.getByText(/cargando asignaciones/i)).toBeInTheDocument();
  });
});

describe("EquiposPage — error", () => {
  it("shows error message with retry button when API fails", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/equipos/", () =>
        HttpResponse.json({ detail: "Internal error" }, { status: 500 })
      )
    );

    renderCoordinacionPage(EquiposPage, { path: "equipos" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });

    expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
  });
});
