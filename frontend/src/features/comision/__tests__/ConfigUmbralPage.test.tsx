/**
 * SC-05 — ConfigUmbralPage tests
 *
 * TDD cycle:
 *   SC-05.1: form pre-populates with data from GET /api/v1/umbral/:id
 *   SC-05.2: shows validation error when porcentaje is out of range
 *   SC-05.4: shows success feedback after successful PATCH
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

    const ventanaInput = screen.getByLabelText(
      /ventana de días/i
    ) as HTMLInputElement;
    expect(ventanaInput.value).toBe("30");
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
  });

  it("shows error feedback when PATCH fails", async () => {
    server.use(
      http.patch("http://localhost:8000/api/v1/umbral/:materiaId", () =>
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
