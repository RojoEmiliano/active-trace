/**
 * UsuariosPage tests
 *
 * TDD cycle:
 *   A-U01: renders usuarios de la API
 *   A-U02: loading state
 *   A-U03: chip 'factura' solo para usuarios facturadores
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderAdminPage } from "./renderAdminPage";
import { UsuariosPage } from "../pages/UsuariosPage";

describe("UsuariosPage — tabla", () => {
  it("renders usuarios devueltos por la API", async () => {
    renderAdminPage(UsuariosPage, { path: "admin/usuarios" });

    await waitFor(() => {
      expect(screen.getByText("Juan Docente")).toBeInTheDocument();
    });

    expect(screen.getByText("María NEXO")).toBeInTheDocument();
    expect(screen.getByText("Carlos Factura")).toBeInTheDocument();
  });

  it("muestra chip 'factura' solo para usuarios con facturador=true", async () => {
    renderAdminPage(UsuariosPage, { path: "admin/usuarios" });

    await waitFor(() => {
      expect(screen.getByText("factura")).toBeInTheDocument();
    });
  });

  it("muestra badge de estado 'activo' para todos los usuarios activos", async () => {
    renderAdminPage(UsuariosPage, { path: "admin/usuarios" });

    await waitFor(() => {
      expect(screen.getAllByText("activo").length).toBe(3);
    });
  });
});

describe("UsuariosPage — loading", () => {
  it("muestra 'Cargando usuarios' mientras carga", () => {
    server.use(
      http.get("http://localhost:8000/api/v1/admin/usuarios", async () => {
        await new Promise((r) => setTimeout(r, 500));
        return HttpResponse.json([]);
      })
    );

    renderAdminPage(UsuariosPage, { path: "admin/usuarios" });

    expect(screen.getByText(/cargando usuarios/i)).toBeInTheDocument();
  });
});
