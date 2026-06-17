/**
 * EditarUsuarioForm tests
 *
 * TDD cycle:
 *   7.3: nombre borrado → muestra "Nombre requerido", no llama a la mutación
 */
import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { EditarUsuarioForm } from "../components/EditarUsuarioForm";

const defaultUsuario = {
  nombre: "Juan",
  apellido: "García",
  email: "juan@test.com",
};

function renderForm(onSubmit = vi.fn(), onCancel = vi.fn()) {
  return render(
    <EditarUsuarioForm
      usuario={defaultUsuario}
      onSubmit={onSubmit}
      onCancel={onCancel}
      isPending={false}
    />
  );
}

describe("EditarUsuarioForm — validación Zod", () => {
  it("7.3: nombre borrado → muestra 'Nombre requerido' sin llamar a onSubmit", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    // Borrar el nombre
    const nombreInput = screen.getByLabelText(/nombre/i);
    await userEvent.clear(nombreInput);

    await userEvent.click(screen.getByRole("button", { name: /guardar/i }));

    await waitFor(() => {
      expect(screen.getByText("Nombre requerido")).toBeInTheDocument();
    });

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("7.3 triangulación: apellido borrado → muestra 'Apellido requerido'", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    const apellidoInput = screen.getByLabelText(/apellido/i);
    await userEvent.clear(apellidoInput);

    await userEvent.click(screen.getByRole("button", { name: /guardar/i }));

    await waitFor(() => {
      expect(screen.getByText("Apellido requerido")).toBeInTheDocument();
    });

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("7.3 datos válidos → llama a onSubmit con los datos correctos", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    // Cambiar nombre: clear primero, luego type
    const nombreInput = screen.getByLabelText(/nombre/i);
    await userEvent.clear(nombreInput);
    await userEvent.type(nombreInput, "Carlos");

    await userEvent.click(screen.getByRole("button", { name: /guardar/i }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalled();
      // RHF calls onSubmit(data, event) — check only the first arg
      const [firstCallData] = onSubmit.mock.calls[0] as [Record<string, string>];
      expect(firstCallData).toMatchObject({
        nombre: "Carlos",
        apellido: "García",
        email: "juan@test.com",
      });
    });
  });
});
