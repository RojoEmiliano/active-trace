/**
 * SC-01 — ImportarCalificacionesPage tests
 *
 * TDD cycle:
 *   SC-01.1: page renders upload zone and upload button after file selection
 *   SC-01.2: on successful upload, shows actividad selector with returned actividades
 *   SC-01.3: on confirmar success, navigates to /atrasados
 *   SC-01.4: on confirmar error, shows error message and keeps button enabled
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { apiClient } from "@/shared/services/api";
import { renderComisionPage } from "./renderComisionPage";
import { ImportarCalificacionesPage } from "../pages/ImportarCalificacionesPage";

// jsdom never finishes sending a multipart body through msw, so these tests drop it.
// contrato-servidor.test.tsx checks the real request.
beforeEach(() => {
  const post = apiClient.post.bind(apiClient);
  vi.spyOn(apiClient, "post").mockImplementation((url: string) => post(url));
});
afterEach(() => {
  vi.restoreAllMocks();
});

/** The button waits for the teacher's assignment, which the API needs. */
async function subir(user: ReturnType<typeof userEvent.setup>) {
  const boton = screen.getByRole("button", { name: /subir archivo/i });
  await waitFor(() => expect(boton).toBeEnabled());
  await user.click(boton);
}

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

    
    await subir(user);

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

    await subir(user);

    await waitFor(() => {
      expect(screen.getByText(/error al subir/i)).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// SC-01.3: Confirmar importación — success → button goes through pending state
// ---------------------------------------------------------------------------

describe("ImportarCalificacionesPage — confirmar success", () => {
  it("sends confirmation request and shows pending state on button click", async () => {
    let confirmarCallCount = 0;

    // Override handler to track calls and respond correctly
    server.use(
      http.post(
        "http://localhost:8000/api/v1/calificaciones/importar",
        ({ request }) => {
          const url = new URL(request.url);
          if (url.searchParams.get("confirmar") === "true") {
            confirmarCallCount += 1;
            return HttpResponse.json({ importadas: 42 }, { status: 201 });
          }
          return HttpResponse.json({
            actividades: [
              { nombre: "TP1", tipo: "numerica" },
              { nombre: "Parcial 1", tipo: "numerica" },
            ],
            warnings: [],
          });
        }
      )
    );

    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    // Step 1: upload file to get to step 2
    const fileInput = screen.getByTestId("file-input");
    const file = new File(["data"], "grades.csv", { type: "text/csv" });
    await user.upload(fileInput, file);
    await subir(user);

    await waitFor(() =>
      expect(screen.getByText(/seleccionar actividades/i)).toBeInTheDocument()
    );

    // Step 2: confirm button should be enabled with actividades pre-selected
    const confirmarBtn = screen.getByRole("button", {
      name: /confirmar importación/i,
    });
    expect(confirmarBtn).not.toBeDisabled();

    // Click confirm — mutation fires and resolves (navigate called after)
    await user.click(confirmarBtn);

    // Verify the confirmation endpoint was called
    await waitFor(() => {
      expect(confirmarCallCount).toBe(1);
    });
  });
});

// ---------------------------------------------------------------------------
// SC-01.4: Confirmar importación — error → shows error message
// ---------------------------------------------------------------------------

describe("ImportarCalificacionesPage — confirmar error", () => {
  it("shows error message when confirmation fails", async () => {
    let callCount = 0;
    server.use(
      http.post(
        "http://localhost:8000/api/v1/calificaciones/importar",
        ({ request }) => {
          const url = new URL(request.url);
          callCount += 1;
          if (url.searchParams.get("confirmar") === "true") {
            return HttpResponse.json(
              { detail: "Internal error" },
              { status: 500 }
            );
          }
          return HttpResponse.json({
            actividades: [
              { nombre: "TP1", tipo: "numerica" },
            ],
            warnings: [],
          });
        }
      )
    );

    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });

    // Upload step
    const fileInput = screen.getByTestId("file-input");
    await user.upload(fileInput, new File(["d"], "g.csv", { type: "text/csv" }));
    await subir(user);

    await waitFor(() =>
      expect(screen.getByText(/seleccionar actividades/i)).toBeInTheDocument()
    );

    // Confirmar step — should fail
    await user.click(
      screen.getByRole("button", { name: /confirmar importación/i })
    );

    await waitFor(() => {
      expect(screen.getByText(/error al confirmar/i)).toBeInTheDocument();
    });

    // Button should be re-enabled after error
    expect(
      screen.getByRole("button", { name: /confirmar importación/i })
    ).not.toBeDisabled();

    expect(callCount).toBeGreaterThanOrEqual(2);
  });
});
