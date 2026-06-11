/**
 * GrillaSalarialPage tests
 *
 * TDD cycle:
 *   F-G01: tab Base renders salarios from API
 *   F-G02: tab Plus renders plus from API
 *   F-G03: loading state
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderFinanzasPage } from "./renderFinanzasPage";
import { GrillaSalarialPage } from "../pages/GrillaSalarialPage";

describe("GrillaSalarialPage — tab Base", () => {
  it("renders salarios base de la API", async () => {
    renderFinanzasPage(GrillaSalarialPage, { path: "liquidaciones/grilla" });

    await waitFor(() => {
      expect(screen.getByText("PROFESOR")).toBeInTheDocument();
    });

    expect(screen.getByText("TUTOR")).toBeInTheDocument();
  });

  it("muestra el botón 'Nuevo' para crear", async () => {
    renderFinanzasPage(GrillaSalarialPage, { path: "liquidaciones/grilla" });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /nuevo/i })).toBeInTheDocument();
    });
  });
});

describe("GrillaSalarialPage — tab Plus", () => {
  it("renders plus de la API al cambiar de tab", async () => {
    const user = userEvent.setup();
    renderFinanzasPage(GrillaSalarialPage, { path: "liquidaciones/grilla" });

    const tabPlus = screen.getByRole("button", { name: /plus/i });
    await user.click(tabPlus);

    await waitFor(() => {
      expect(screen.getByText("Plus comisión A")).toBeInTheDocument();
    });
  });
});

describe("GrillaSalarialPage — loading", () => {
  it("muestra 'Cargando grilla base' mientras carga", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/liquidaciones/grilla/base", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderFinanzasPage(GrillaSalarialPage, { path: "liquidaciones/grilla" });

    expect(screen.getByText(/cargando grilla base/i)).toBeInTheDocument();
  });
});
