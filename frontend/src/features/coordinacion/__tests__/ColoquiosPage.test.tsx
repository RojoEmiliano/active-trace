/**
 * SC-C06 — ColoquiosPage tests
 *
 * TDD cycle:
 *   SC-C06.1: renders metricas and convocatorias list
 *   SC-C06.2: loading state
 *   SC-C06.3: create form shows on button click
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { ColoquiosPage } from "../coloquios/pages/ColoquiosPage";

describe("ColoquiosPage — happy path", () => {
  it("renders metricas cards", async () => {
    renderCoordinacionPage(ColoquiosPage, { path: "coloquios" });

    await waitFor(() => {
      expect(screen.getByText("45")).toBeInTheDocument();
    });

    expect(screen.getByText("Alumnos convocados")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("renders convocatorias list", async () => {
    renderCoordinacionPage(ColoquiosPage, { path: "coloquios" });

    await waitFor(() => {
      expect(screen.getByText("Coloquio Final")).toBeInTheDocument();
    });
  });
});

describe("ColoquiosPage — loading", () => {
  it("shows loading indicator while fetching convocatorias", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/coloquios/convocatorias", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderCoordinacionPage(ColoquiosPage, { path: "coloquios" });

    expect(screen.getByText(/cargando convocatorias/i)).toBeInTheDocument();
  });
});

describe("ColoquiosPage — error state", () => {
  it("muestra error state cuando la API responde con error", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/coloquios/convocatorias", () => {
        return HttpResponse.json({ detail: "error" }, { status: 500 });
      })
    );

    renderCoordinacionPage(ColoquiosPage, { path: "coloquios" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
  });
});

describe("ColoquiosPage — create flow", () => {
  it("shows create form when 'Nueva convocatoria' is clicked", async () => {
    const user = userEvent.setup();
    renderCoordinacionPage(ColoquiosPage, { path: "coloquios" });

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /nueva convocatoria/i })
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /nueva convocatoria/i }));

    expect(screen.getByText("Nueva convocatoria")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /guardar/i })).toBeInTheDocument();
  });
});
