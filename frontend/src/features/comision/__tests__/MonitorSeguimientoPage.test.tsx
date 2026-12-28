/**
 * SC-04 — MonitorSeguimientoPage tests
 *
 * TDD cycle:
 *   SC-04.1: renders each student with their activity counts
 *   SC-04.2: error and empty states
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderComisionPage } from "./renderComisionPage";
import { MonitorSeguimientoPage } from "../pages/MonitorSeguimientoPage";

// ---------------------------------------------------------------------------
// SC-04.1: Activity counts per student
// ---------------------------------------------------------------------------

describe("MonitorSeguimientoPage — happy path", () => {
  it("renders each student's activity counts and status", async () => {
    renderComisionPage(MonitorSeguimientoPage, { cohorteId: "co1", path: "monitor" });

    const fila = (await screen.findByText("García, Ana")).closest("tr")!;
    const valores = [...fila.querySelectorAll("td")].map((td) => td.textContent);
    // total, aprobadas, reprobadas, sin calificar
    expect(valores).toEqual(["García, Ana", "5", "3", "1", "1", "Atrasado"]);

    expect(screen.getByText("López, Bruno").closest("tr")).toHaveTextContent("Al día");
  });

  it("asks only for the course in the address", async () => {
    let pedido: URLSearchParams | undefined;
    server.use(
      http.get("http://localhost:8000/api/v1/monitores/seguimiento", ({ request }) => {
        pedido = new URL(request.url).searchParams;
        return HttpResponse.json([]);
      })
    );

    renderComisionPage(MonitorSeguimientoPage, { cohorteId: "co1", path: "monitor" });

    await waitFor(() => expect(pedido).toBeDefined());
    expect(pedido!.get("materia_id")).toBe("m1");
    expect(pedido!.get("cohorte_id")).toBe("co1");
  });
});

// ---------------------------------------------------------------------------
// SC-04.2: Error and empty states
// ---------------------------------------------------------------------------

describe("MonitorSeguimientoPage — error", () => {
  it("shows error message with retry button when API fails", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/monitores/seguimiento", () =>
        HttpResponse.json({ detail: "Server error" }, { status: 500 })
      )
    );

    renderComisionPage(MonitorSeguimientoPage, { cohorteId: "co1", path: "monitor" });

    await waitFor(() => {
      expect(
        screen.getByText(/error al cargar los datos del monitor/i)
      ).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /reintentar/i })
    ).toBeInTheDocument();
  });

  it("shows empty state message when the course has no students", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/monitores/seguimiento", () =>
        HttpResponse.json([])
      )
    );

    renderComisionPage(MonitorSeguimientoPage, { cohorteId: "co1", path: "monitor" });

    await waitFor(() => {
      expect(
        screen.getByText(/no hay alumnos en esta comisión/i)
      ).toBeInTheDocument();
    });
  });
});
