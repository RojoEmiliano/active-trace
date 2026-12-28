/**
 * SC-03 — ComunicarAtrasadosPage tests
 *
 * TDD cycle:
 *   SC-03.1: renders form with asunto and cuerpo fields
 *   SC-03.3: shows success feedback after successful POST
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderComisionPage } from "./renderComisionPage";
import { ComunicarAtrasadosPage } from "../pages/ComunicarAtrasadosPage";

// ---------------------------------------------------------------------------
// SC-03.1: Renders the form
// ---------------------------------------------------------------------------

describe("ComunicarAtrasadosPage — render", () => {
  it("renders asunto and cuerpo fields plus submit button", () => {
    renderComisionPage(ComunicarAtrasadosPage, { path: "comunicar" });

    expect(screen.getByLabelText(/asunto/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/cuerpo del mensaje/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /enviar mensajes/i })
    ).toBeInTheDocument();
  });

  it("shows preview toggle button", () => {
    renderComisionPage(ComunicarAtrasadosPage, { path: "comunicar" });

    expect(
      screen.getByRole("button", { name: /vista previa/i })
    ).toBeInTheDocument();
  });

  it("sends the user to choose students when none were selected", async () => {
    renderComisionPage(ComunicarAtrasadosPage, { path: "comunicar" });

    expect(screen.getByRole("button", { name: /enviar mensajes/i })).toBeDisabled();
    await waitFor(() =>
      expect(screen.getByRole("link", { name: /seleccionar alumnos/i })).toHaveAttribute(
        "href",
        "/comision/co1/m1/atrasados"
      )
    );
  });
});

// ---------------------------------------------------------------------------
// SC-03.3: Success feedback
// ---------------------------------------------------------------------------

describe("ComunicarAtrasadosPage — submit", () => {
  it("shows success message after form submit with pre-selected alumnos", async () => {
    const user = userEvent.setup();
    renderComisionPage(ComunicarAtrasadosPage, {
      path: "comunicar",
      locationState: { alumnoIds: ["a1", "a2"] },
    });

    await user.type(
      screen.getByLabelText(/asunto/i),
      "Recordatorio de entregas"
    );
    await user.type(
      screen.getByLabelText(/cuerpo del mensaje/i),
      "Por favor ponete al día."
    );

    await user.click(screen.getByRole("button", { name: /enviar mensajes/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/mensajes encolados correctamente/i)
      ).toBeInTheDocument();
    });
  });

  it("shows preview panel after clicking preview with content typed", async () => {
    const user = userEvent.setup();
    renderComisionPage(ComunicarAtrasadosPage, { path: "comunicar" });

    await user.type(screen.getByLabelText(/asunto/i), "Mi asunto");
    await user.type(
      screen.getByLabelText(/cuerpo del mensaje/i),
      "El cuerpo del mensaje"
    );
    await user.click(screen.getByRole("button", { name: /vista previa/i }));

    await waitFor(() => {
      expect(screen.getByText("Mi asunto")).toBeInTheDocument();
    });
    expect(screen.getByText("El cuerpo del mensaje")).toBeInTheDocument();
  });
});
