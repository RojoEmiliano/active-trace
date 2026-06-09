/**
 * SC-C04 — TareasPage tests
 *
 * TDD cycle:
 *   SC-C04.1: renders tareas list from API
 *   SC-C04.2: loading state
 *   SC-C04.3: shows create form on button click
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { TareasPage } from "../tareas/pages/TareasPage";

describe("TareasPage — happy path", () => {
  it("renders tareas list returned by the API", async () => {
    renderCoordinacionPage(TareasPage, { path: "tareas" });

    await waitFor(() => {
      expect(screen.getByText("Revisar entregas TP1")).toBeInTheDocument();
    });

    expect(screen.getByText("Cargar notas parcial")).toBeInTheDocument();
  });

  it("shows estado selector for each tarea", async () => {
    renderCoordinacionPage(TareasPage, { path: "tareas" });

    await waitFor(() => {
      const selectors = screen.getAllByRole("combobox");
      expect(selectors.length).toBeGreaterThan(0);
    });
  });
});

describe("TareasPage — loading", () => {
  it("shows loading indicator while fetching", () => {
    server.use(
      http.get("http://localhost:8000/api/tareas/", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json({ items: [], total: 0, page: 1, page_size: 20 });
      })
    );

    renderCoordinacionPage(TareasPage, { path: "tareas" });

    expect(screen.getByText(/cargando tareas/i)).toBeInTheDocument();
  });
});

describe("TareasPage — create flow", () => {
  it("shows create form when 'Nueva tarea' is clicked", async () => {
    const user = userEvent.setup();
    renderCoordinacionPage(TareasPage, { path: "tareas" });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /nueva tarea/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /nueva tarea/i }));

    expect(screen.getByLabelText(/título/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^crear$/i })).toBeInTheDocument();
  });
});
