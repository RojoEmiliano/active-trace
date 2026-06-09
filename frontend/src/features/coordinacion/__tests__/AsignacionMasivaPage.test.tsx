/**
 * SC-C02 — AsignacionMasivaPage tests
 *
 * TDD cycle:
 *   SC-C02.1: renders form fields
 *   SC-C02.2: shows validation errors on empty submit
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderCoordinacionPage } from "./renderCoordinacionPage";
import { AsignacionMasivaPage } from "../equipos/pages/AsignacionMasivaPage";

describe("AsignacionMasivaPage — render", () => {
  it("renders the rol and vigencia fields", () => {
    renderCoordinacionPage(AsignacionMasivaPage, { path: "equipos/masiva" });

    expect(screen.getByRole("combobox")).toBeInTheDocument();
    expect(screen.getByLabelText(/vigencia desde/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /asignar docentes/i })).toBeInTheDocument();
  });
});

describe("AsignacionMasivaPage — validation", () => {
  it("shows validation error for missing date when rol is selected", async () => {
    const user = userEvent.setup();
    renderCoordinacionPage(AsignacionMasivaPage, { path: "equipos/masiva" });

    // Make form dirty by selecting a rol
    await user.selectOptions(screen.getByRole("combobox"), "profesor");

    // Submit without filling required date
    const submitBtn = screen.getByRole("button", { name: /asignar docentes/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/la fecha de inicio es requerida/i)).toBeInTheDocument();
    });
  });
});
