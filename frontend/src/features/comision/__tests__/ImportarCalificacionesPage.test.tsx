/**
 * SC-01 — ImportarCalificacionesPage tests
 *
 * TDD cycle:
 *   SC-01.1: page renders upload zone and upload button after file selection
 *   SC-01.2: on successful upload, shows actividad selector with returned actividades
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderComisionPage } from "./renderComisionPage";
import { ImportarCalificacionesPage } from "../pages/ImportarCalificacionesPage";

// ---------------------------------------------------------------------------
// SC-01.1: Page renders with upload zone
// ---------------------------------------------------------------------------

describe("ImportarCalificacionesPage — render", () => {
  it("renders the upload zone and title", () => {
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    expect(
      screen.getByText(/importar calificaciones/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /zona de carga/i })
    ).toBeInTheDocument();
  });

  it("shows upload button after a file is selected", async () => {
    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    const fileInput = screen.getByTestId("file-input");
    const file = new File(["col1,col2"], "grades.csv", { type: "text/csv" });
    await user.upload(fileInput, file);

    expect(
      screen.getByRole("button", { name: /subir archivo/i })
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// SC-01.2: On successful upload shows actividad selector
// ---------------------------------------------------------------------------

describe("ImportarCalificacionesPage — upload success", () => {
  it("shows actividad selector after successful upload", async () => {
    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    const fileInput = screen.getByTestId("file-input");
    const file = new File(["data"], "grades.csv", { type: "text/csv" });
    await user.upload(fileInput, file);

    const uploadBtn = screen.getByRole("button", { name: /subir archivo/i });
    await user.click(uploadBtn);

    await waitFor(() => {
      expect(
        screen.getByText(/seleccionar actividades/i)
      ).toBeInTheDocument();
    });

    expect(screen.getByText("TP1")).toBeInTheDocument();
    expect(screen.getByText("Parcial 1")).toBeInTheDocument();
  });

  it("shows error message when upload fails", async () => {
    server.use(
      http.post("http://localhost:8000/api/v1/calificaciones/importar", () =>
        HttpResponse.json({ detail: "Server error" }, { status: 500 })
      )
    );

    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    const fileInput = screen.getByTestId("file-input");
    const file = new File(["data"], "grades.csv", { type: "text/csv" });
    await user.upload(fileInput, file);

    await user.click(screen.getByRole("button", { name: /subir archivo/i }));

    await waitFor(() => {
      expect(screen.getByText(/error al subir/i)).toBeInTheDocument();
    });
  });
});
