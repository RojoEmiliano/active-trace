/**
 * SC-05 — ConfigUmbralPage tests
 *
 * TDD cycle:
 *   SC-05.1: form pre-populates with data from GET /api/v1/umbral/
 *   SC-05.2: shows validation error when porcentaje is out of range
 *   SC-05.4: shows success feedback after saving
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { server } from "@/tests/mocks/server";
import { http, HttpResponse } from "msw";
import { renderComisionPage } from "./renderComisionPage";
import { ConfigUmbralPage } from "../pages/ConfigUmbralPage";

// ---------------------------------------------------------------------------
// SC-05.1: Form pre-populates from GET
// ---------------------------------------------------------------------------

describe("ConfigUmbralPage — initial load", () => {
  it("pre-populates the form with current umbral values", async () => {
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    await waitFor(() => {
      const porcentajeInput = screen.getByLabelText(
        /porcentaje mínimo/i
      ) as HTMLInputElement;
      expect(porcentajeInput.value).toBe("60");
    });

    expect(screen.getByLabelText(/valores textuales/i)).toHaveValue(
      "Satisfactorio, Supera lo esperado"
    );
  });

  it("does not offer a made-up value while the assignment is loading", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/equipos/mis-asignaciones", async () => {
        await new Promise((r) => setTimeout(r, 300));
        return HttpResponse.json([]);
      })
    );
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    expect(screen.getByText(/cargando configuración/i)).toBeInTheDocument();
    expect(screen.queryByLabelText(/porcentaje mínimo/i)).not.toBeInTheDocument();

    // Without an assignment there is nothing to save: say so, no dead form
    expect(await screen.findByText(/no tenés una asignación vigente/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /guardar/i })).not.toBeInTheDocument();
  });

  it("offers a retry when the assignments fail to load", async () => {
    server.use(
      http.get("http://localhost:8000/api/v1/equipos/mis-asignaciones", () =>
        HttpResponse.json({ detail: "x" }, { status: 500 })
      )
    );
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    expect(await screen.findByRole("button", { name: /reintentar/i })).toBeInTheDocument();
    expect(screen.queryByText(/no tenés una asignación/i)).not.toBeInTheDocument();
  });

  it("renders the save button", async () => {
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /guardar cambios/i })
      ).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// SC-05.2: Validation
// ---------------------------------------------------------------------------

describe("ConfigUmbralPage — validation", () => {
  it("shows validation error when porcentaje exceeds 100", async () => {
    const user = userEvent.setup();
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    // Wait for data to load and reset() to populate the form with 60
    await waitFor(() => {
      const input = screen.getByLabelText(/porcentaje mínimo/i) as HTMLInputElement;
      expect(input.value).toBe("60");
    });

    const porcentajeInput = screen.getByLabelText(/porcentaje mínimo/i);
    // React 18 maps onChange to native `input` events (not `change`) — use fireEvent.input
    // to reliably trigger RHF's onChange handler on a type="number" input in jsdom.
    fireEvent.input(porcentajeInput, { target: { value: "150" } });

    // Wait for RHF to mark form dirty and enable the submit button
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /guardar cambios/i })).not.toBeDisabled();
    });

    await user.click(screen.getByRole("button", { name: /guardar cambios/i }));

    await waitFor(() => {
      expect(screen.getByText(/máximo 100/i)).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// SC-05.4: Success feedback
// ---------------------------------------------------------------------------

describe("ConfigUmbralPage — submit success", () => {
  it("shows success message after saving a changed porcentaje", async () => {
    let enviado: unknown;
    server.use(
      http.post("http://localhost:8000/api/v1/umbral/", async ({ request }) => {
        enviado = await request.json();
        return HttpResponse.json({ id: "umbral-1", ...(enviado as object) }, { status: 201 });
      })
    );
    const user = userEvent.setup();
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    await waitFor(() => {
      expect(screen.getByLabelText(/porcentaje mínimo/i)).toBeInTheDocument();
    });

    // Modify the porcentaje to make the form dirty
    const porcentajeInput = screen.getByLabelText(/porcentaje mínimo/i);
    await user.clear(porcentajeInput);
    await user.type(porcentajeInput, "70");

    await user.click(screen.getByRole("button", { name: /guardar cambios/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/umbral actualizado correctamente/i)
      ).toBeInTheDocument();
    });
    expect(enviado).toEqual({
      asignacion_id: "asig1",
      materia_id: "m1",
      umbral_pct: 70,
      valores_aprobatorios: ["Satisfactorio", "Supera lo esperado"],
    });
  });

  it("shows error feedback when saving fails", async () => {
    server.use(
      http.post("http://localhost:8000/api/v1/umbral/", () =>
        HttpResponse.json({ detail: "Server error" }, { status: 500 })
      )
    );

    const user = userEvent.setup();
    renderComisionPage(ConfigUmbralPage, { path: "umbral" });

    await waitFor(() => {
      expect(screen.getByLabelText(/porcentaje mínimo/i)).toBeInTheDocument();
    });

    const porcentajeInput = screen.getByLabelText(/porcentaje mínimo/i);
    await user.clear(porcentajeInput);
    await user.type(porcentajeInput, "55");

    await user.click(screen.getByRole("button", { name: /guardar cambios/i }));

    await waitFor(() => {
      expect(screen.getByText(/error al guardar/i)).toBeInTheDocument();
    });
  });
});
