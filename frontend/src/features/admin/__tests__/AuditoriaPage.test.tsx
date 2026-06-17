/**
 * AuditoriaPage tests
 *
 * TDD cycle:
 *   A-A01: renders audit_log de la API
 *   A-A02: loading state
 *   A-A03: muestra fecha, accion y actor
 *   A-A04: error state — 500
 *   A-A05: error state — 403
 *   A-A06: click Reintentar invoca refetch
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
      const elements = screen.getAllByText(/127\.0\.0\.1/);
      expect(elements.length).toBeGreaterThan(0);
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
      http.get("http://localhost:8000/api/v1/auditoria/log", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json({ items: [], total: 0 });
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    expect(screen.getByText(/cargando eventos/i)).toBeInTheDocument();
  });
});

describe("AuditoriaPage — vacío", () => {
  it("muestra mensaje cuando no hay eventos", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/auditoria/log", () => {
        return HttpResponse.json({ items: [], total: 0 });
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText(/no hay eventos/i)).toBeInTheDocument();
    });
  });
});

describe("AuditoriaPage — error state", () => {
  it("muestra error state cuando el handler MSW responde 500", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/auditoria/log", () => {
        return HttpResponse.json({ detail: "Internal server error" }, { status: 500 });
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
  });

  it("muestra error state cuando el handler MSW responde 403", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/auditoria/log", () => {
        return HttpResponse.json({ detail: "Forbidden" }, { status: 403 });
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByText(/error al cargar/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
  });

  it("click en Reintentar dispara una nueva petición", async () => {
    const user = userEvent.setup();
    let callCount = 0;

    server.use(
      http.get("http://localhost:8000/api/v1/auditoria/log", () => {
        callCount += 1;
        return HttpResponse.json({ detail: "error" }, { status: 500 });
      })
    );

    renderAdminPage(AuditoriaPage, { path: "admin/auditoria" });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /reintentar/i })).toBeInTheDocument();
    });

    const callsBefore = callCount;
    await user.click(screen.getByRole("button", { name: /reintentar/i }));

    await waitFor(() => {
      expect(callCount).toBeGreaterThan(callsBefore);
    });
  });
});
