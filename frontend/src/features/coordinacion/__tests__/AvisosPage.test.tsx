/**
 * SC-C03 — AvisosPage tests
 *
 * TDD cycle:
 *   SC-C03.1: renders avisos list from API
 *   SC-C03.2: loading state
 *   SC-C03.3: create button shows form
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { AvisosPage } from "../avisos/pages/AvisosPage";

describe("AvisosPage — happy path", () => {
  it("renders avisos list returned by the API", async () => {
    renderCoordinacionPage(AvisosPage, { path: "avisos" });

    await waitFor(() => {
      expect(screen.getByText("Inicio de cuatrimestre")).toBeInTheDocument();
    });

    expect(screen.getByText(/bienvenidos/i)).toBeInTheDocument();
  });

  it("shows severity badge", async () => {
    renderCoordinacionPage(AvisosPage, { path: "avisos" });

    await waitFor(() => {
      expect(screen.getByText("info")).toBeInTheDocument();
    });
  });
});

describe("AvisosPage — loading", () => {
  it("shows loading indicator while data is being fetched", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/avisos/", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderCoordinacionPage(AvisosPage, { path: "avisos" });

    expect(screen.getByText(/cargando avisos/i)).toBeInTheDocument();
  });
});

describe("AvisosPage — create flow", () => {
  it("shows create form when 'Nuevo aviso' button is clicked", async () => {
    const user = userEvent.setup();
    renderCoordinacionPage(AvisosPage, { path: "avisos" });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /nuevo aviso/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /nuevo aviso/i }));

    expect(screen.getByLabelText(/título/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /guardar/i })).toBeInTheDocument();
  });
});
