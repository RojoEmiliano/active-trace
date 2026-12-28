/**
 * ColoquiosAlumnoPage tests
 *
 * TDD cycle:
 *   7.4: sin convocatorias → mensaje informativo, botón deshabilitado
 *   7.5: con convocatorias → <select> visible, sin input de texto libre de UUID
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/mocks/server";
import { renderWithProviders } from "@/tests/renderWithProviders";
import { ColoquiosAlumnoPage } from "../pages/ColoquiosAlumnoPage";

const BASE_URL = "http://localhost:8000";

function renderPage() {
  return renderWithProviders(<ColoquiosAlumnoPage />);
}

describe("ColoquiosAlumnoPage — sin convocatorias", () => {
  it("7.4: muestra mensaje informativo y botón de reserva deshabilitado cuando no hay convocatorias", async () => {
    server.use(
      // Sin reservas activas
      http.get(`${BASE_URL}/api/v1/coloquios/mis-reservas`, () =>
        HttpResponse.json([])
      ),
      // Sin convocatorias disponibles
      http.get(`${BASE_URL}/api/v1/coloquios/convocatorias/mis-convocatorias`, () =>
        HttpResponse.json([])
      )
    );

    renderPage();

    await waitFor(() => {
      expect(
        screen.getByText(/no hay convocatorias disponibles/i)
      ).toBeInTheDocument();
    });

    const boton = screen.queryByRole("button", { name: /reservar/i });
    if (boton) {
      expect(boton).toBeDisabled();
    }
  });
});

describe("ColoquiosAlumnoPage — error", () => {
  it("no dice que no hay convocatorias cuando en realidad falló la carga", async () => {
    server.use(
      http.get(`${BASE_URL}/api/v1/coloquios/mis-reservas`, () => HttpResponse.json([])),
      http.get(`${BASE_URL}/api/v1/coloquios/convocatorias/mis-convocatorias`, () =>
        HttpResponse.json({ detail: "x" }, { status: 500 })
      )
    );
    renderPage();

    expect(await screen.findByRole("button", { name: /reintentar/i })).toBeInTheDocument();
    expect(screen.queryByText(/no hay convocatorias/i)).not.toBeInTheDocument();
  });
});

describe("ColoquiosAlumnoPage — con convocatorias", () => {
  it("7.5: muestra <select> de convocatorias sin input de texto libre de UUID", async () => {
    server.use(
      http.get(`${BASE_URL}/api/v1/coloquios/mis-reservas`, () =>
        HttpResponse.json([])
      ),
      http.get(`${BASE_URL}/api/v1/coloquios/convocatorias/mis-convocatorias`, () =>
        HttpResponse.json([
          {
            id: "conv1",
            tenant_id: "t1",
            materia_id: "m1",
            cohorte_id: "co1",
            tipo: "coloquio",
            instancia: "Coloquio Final",
            dias_disponibles: 3,
            fecha_inicio: "2025-07-01T00:00:00Z",
            cupos_por_dia: 10,
            created_at: "2025-06-01T00:00:00Z",
            cupos_libres: 2,
            convocados: 28,
            reservas_activas: 28,
          },
        ])
      )
    );

    renderPage();

    await waitFor(() => {
      // El select con las convocatorias debe estar visible
      expect(screen.getByRole("combobox")).toBeInTheDocument();
    });

    // Debe mostrar la opción de la convocatoria
    expect(screen.getByText(/Coloquio Final/i)).toBeInTheDocument();
    // The day the coordinator chose, not the one before it (Argentina is UTC-3)
    expect(screen.getByText(/Coloquio Final/i)).toHaveTextContent(/1 (de )?jul/i);

    // NO debe existir un input de texto libre para UUID
    const inputs = screen.queryAllByPlaceholderText(/uuid/i);
    expect(inputs).toHaveLength(0);
  });

  it("7.5 triangulación: la opción de cada convocatoria muestra el nombre de la instancia", async () => {
    server.use(
      http.get(`${BASE_URL}/api/v1/coloquios/mis-reservas`, () =>
        HttpResponse.json([])
      ),
      http.get(`${BASE_URL}/api/v1/coloquios/convocatorias/mis-convocatorias`, () =>
        HttpResponse.json([
          {
            id: "conv1",
            tenant_id: "t1",
            materia_id: "m1",
            cohorte_id: "co1",
            tipo: "coloquio",
            instancia: "Primera Oportunidad",
            dias_disponibles: 2,
            fecha_inicio: "2025-07-01T00:00:00Z",
            cupos_por_dia: 5,
            created_at: "2025-06-01T00:00:00Z",
            cupos_libres: 3,
            convocados: 10,
            reservas_activas: 7,
          },
          {
            id: "conv2",
            tenant_id: "t1",
            materia_id: "m1",
            cohorte_id: "co1",
            tipo: "coloquio",
            instancia: "Segunda Oportunidad",
            dias_disponibles: 2,
            fecha_inicio: "2025-08-01T00:00:00Z",
            cupos_por_dia: 5,
            created_at: "2025-06-01T00:00:00Z",
            cupos_libres: 5,
            convocados: 10,
            reservas_activas: 5,
          },
        ])
      )
    );

    renderPage();

    await waitFor(() => {
      expect(screen.getByText(/Primera Oportunidad/i)).toBeInTheDocument();
      expect(screen.getByText(/Segunda Oportunidad/i)).toBeInTheDocument();
    });
  });
});
