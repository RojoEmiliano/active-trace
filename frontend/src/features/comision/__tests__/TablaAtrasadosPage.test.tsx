/**
 * SC-02 — TablaAtrasadosPage tests
 *
 * TDD cycle:
 *   SC-02.1: renders list of alumnos atrasados from API
 *   SC-02.2: shows loading state while fetching
 *   SC-02.3: shows error + retry button when API fails
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderComisionPage } from "./renderComisionPage";
import { TablaAtrasadosPage } from "../pages/TablaAtrasadosPage";

// ---------------------------------------------------------------------------
// SC-02.1: Renders alumnos list
// ---------------------------------------------------------------------------

describe("TablaAtrasadosPage — happy path", () => {
  it("renders alumnos atrasados returned by the API", async () => {
    renderComisionPage(TablaAtrasadosPage, { path: "atrasados" });

    await waitFor(() => {
      expect(screen.getByText("Ana García")).toBeInTheDocument();
    });

    expect(screen.getByText("Bruno López")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument(); // entregas_faltantes
  });

  it("shows 'Comunicar' button when a row is selected", async () => {
    const user = userEvent.setup();
    renderComisionPage(TablaAtrasadosPage, { path: "atrasados" });

    await waitFor(() => {
      expect(screen.getByText("Ana García")).toBeInTheDocument();
    });

    // Click the row to select it
    const row = screen.getByText("Ana García").closest("tr");
    if (row) await user.click(row);

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /comunicar/i })
      ).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// SC-02.2: Loading state
// ---------------------------------------------------------------------------

describe("TablaAtrasadosPage — loading", () => {
  it("shows loading indicator while data is being fetched", () => {
    // Use a delayed response so the loading state is visible on render
    server.use(
      http.get("http://localhost:8000/api/v1/analisis/atrasados", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderComisionPage(TablaAtrasadosPage, { path: "atrasados" });

    expect(screen.getByText(/cargando/i)).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// SC-02.3: Error state
// ---------------------------------------------------------------------------

describe("TablaAtrasadosPage — error", () => {
  it("shows error message with retry button when API fails", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/analisis/atrasados", () =>
        HttpResponse.json({ detail: "Internal error" }, { status: 500 })
      )
    );

    renderComisionPage(TablaAtrasadosPage, { path: "atrasados" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /reintentar/i })
    ).toBeInTheDocument();
  });
});
