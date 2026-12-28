/**
 * AsignacionMasivaPage tests
 *
 * TDD cycle:
 *   7.6: sin usuarios seleccionados → botón "Confirmar" deshabilitado
 *   7.7: usuarios seleccionados → submit envía usuario_ids como array no vacío de UUIDs
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/mocks/server";
import { renderWithProviders } from "@/tests/renderWithProviders";
import { AsignacionMasivaPage } from "../pages/AsignacionMasivaPage";

const BASE_URL = "http://localhost:8000";

const MOCK_USUARIOS = [
  {
    id: "550e8400-e29b-41d4-a716-446655440001",
    email: "juan@test.com",
    nombre: "Juan",
    apellidos: "García",
    estado: "activo",
    facturador: false,
    created_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "550e8400-e29b-41d4-a716-446655440002",
    email: "maria@test.com",
    nombre: "María",
    apellidos: "López",
    estado: "activo",
    facturador: false,
    created_at: "2026-01-01T00:00:00Z",
  },
];

function renderPage() {
  return renderWithProviders(<AsignacionMasivaPage />);
}

describe("AsignacionMasivaPage — multiselect de usuarios", () => {
  it("7.6: sin usuarios seleccionados → botón 'Confirmar' está deshabilitado", async () => {
    server.use(
      http.get(`${BASE_URL}/api/v1/admin/usuarios`, () =>
        HttpResponse.json(MOCK_USUARIOS)
      )
    );

    renderPage();

    await waitFor(() => {
      expect(screen.getByLabelText(/docentes a asignar/i)).toBeInTheDocument();
    });

    const boton = screen.getByRole("button", { name: /asignar docentes/i });
    expect(boton).toBeDisabled();
  });

  it("7.6 triangulación: sin usuarios cargados → selector múltiple presente pero sin opciones de docentes", async () => {
    server.use(
      http.get(`${BASE_URL}/api/v1/admin/usuarios`, () =>
        HttpResponse.json([])
      )
    );

    renderPage();

    // Esperar que se resuelva la query
    await waitFor(() => {
      expect(screen.getByLabelText(/docentes a asignar/i)).toBeInTheDocument();
    });

    // El select múltiple existe pero no tiene opciones de usuarios
    const selectEl = screen.getByLabelText(/docentes a asignar/i) as HTMLSelectElement;
    expect(selectEl.multiple).toBe(true);
    expect(selectEl.options).toHaveLength(0);
  });

  it("7.7: seleccionando un usuario → el botón 'Confirmar' se habilita y el submit incluye usuario_ids", async () => {
    const capturedBodies: unknown[] = [];

    server.use(
      http.get(`${BASE_URL}/api/v1/admin/usuarios`, () =>
        HttpResponse.json(MOCK_USUARIOS)
      ),
      http.post(`${BASE_URL}/api/v1/equipos/masiva`, async ({ request }) => {
        const body = await request.json();
        capturedBodies.push(body);
        return HttpResponse.json([], { status: 201 });
      })
    );

    renderPage();

    // Esperar a que las opciones de usuarios se carguen en el multiselect
    // Component renders as "apellidos nombre — email"
    const selectEl = screen.getByLabelText(
      /docentes a asignar/i
    ) as HTMLSelectElement;

    await waitFor(() => {
      expect(selectEl.options.length).toBeGreaterThan(0);
    });

    // Seleccionar un usuario usando selectOptions (maneja <select multiple> correctamente)
    await userEvent.selectOptions(
      selectEl,
      "550e8400-e29b-41d4-a716-446655440001"
    );

    // Completar los otros campos requeridos
    const rolSelect = screen.getByLabelText(/rol/i);
    await screen.findByRole("option", { name: "PROFESOR" });
    await userEvent.selectOptions(rolSelect, "PROFESOR");

    const desdeInput = screen.getByLabelText(/vigencia desde/i);
    await userEvent.type(desdeInput, "2025-03-01");

    // El botón de submit debería estar habilitado ahora
    const boton = screen.getByRole("button", { name: /asignar docentes/i });
    expect(boton).not.toBeDisabled();

    await userEvent.click(boton);

    await waitFor(() => {
      expect(capturedBodies.length).toBeGreaterThan(0);
      const body = capturedBodies[0] as { usuario_ids: string[] };
      expect(body.usuario_ids).toContain(
        "550e8400-e29b-41d4-a716-446655440001"
      );
      expect(body.usuario_ids.length).toBeGreaterThan(0);
    });
  });
});
