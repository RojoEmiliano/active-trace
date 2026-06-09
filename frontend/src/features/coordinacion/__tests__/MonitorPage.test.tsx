/**
 * SC-C05 — MonitorPage tests
 *
 * TDD cycle:
 *   SC-C05.1: renders alumnos atrasados from API
 *   SC-C05.2: loading state
 *   SC-C05.3: error + retry button when API fails
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { MonitorPage } from "../monitor/pages/MonitorPage";

describe("MonitorPage — happy path", () => {
  it("renders alumnos atrasados from the API", async () => {
    renderCoordinacionPage(MonitorPage, { path: "monitor" });

    await waitFor(() => {
      expect(screen.getByText("Ana García")).toBeInTheDocument();
    });

    expect(screen.getByText("Bruno López")).toBeInTheDocument();
  });
});

describe("MonitorPage — loading", () => {
  it("shows loading indicator while fetching", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/analisis/atrasados", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderCoordinacionPage(MonitorPage, { path: "monitor" });

    expect(screen.getByText(/cargando monitor/i)).toBeInTheDocument();
  });
});

describe("MonitorPage — error", () => {
  it("shows error message with retry button when API fails", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/analisis/atrasados", () =>
        HttpResponse.json({ detail: "Internal error" }, { status: 500 })
      )
    );

    renderCoordinacionPage(MonitorPage, { path: "monitor" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });

    expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
  });
});
