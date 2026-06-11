/**
 * AuditoriaPage tests
 *
 * TDD cycle:
 *   A-A01: renders audit_log de la API
 *   A-A02: loading state
 *   A-A03: muestra fecha, accion y actor
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderAdminPage } from "./renderAdminPage";
import { AuditoriaPage } from "../pages/AuditoriaPage";

describe("AuditoriaPage — tabla", () => {
  it("renders eventos del log de auditoría", async () => {
    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText("LOGIN")).toBeInTheDocument();
    });

    expect(screen.getByText("LIQUIDACION_CALCULAR")).toBeInTheDocument();
  });

  it("muestra el detalle truncado de cada evento", async () => {
    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText(/127\.0\.0\.1/)).toBeInTheDocument();
    });
  });

  it("muestra filas_afectadas donde aplica", async () => {
    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText("3")).toBeInTheDocument();
    });
  });
});

describe("AuditoriaPage — loading", () => {
  it("muestra 'Cargando eventos' mientras carga", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/auditoria", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    expect(screen.getByText(/cargando eventos/i)).toBeInTheDocument();
  });
});

describe("AuditoriaPage — vacío", () => {
  it("muestra mensaje cuando no hay eventos", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/auditoria", () => {
        return HttpResponse.json([]);
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText(/no hay eventos/i)).toBeInTheDocument();
    });
  });
});
