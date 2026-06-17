/**
 * CrearUsuarioForm tests
 *
 * TDD cycle:
 *   7.1: email vacío → muestra "Email inválido", no llama a la mutación
 *   7.2: datos válidos → llama a la mutación y cierra el formulario
 */
import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CrearUsuarioForm } from "../components/CrearUsuarioForm";

function renderForm(onSubmit = vi.fn(), onCancel = vi.fn()) {
  return render(
    <CrearUsuarioForm onSubmit={onSubmit} onCancel={onCancel} isPending={false} />
  );
}

describe("CrearUsuarioForm — validación Zod", () => {
  it("7.1: email vacío → muestra 'Email inválido' sin llamar a onSubmit", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    // Llenar campos obligatorios, dejar email vacío
    await userEvent.type(screen.getByLabelText(/nombre/i), "Juan");
    await userEvent.type(screen.getByLabelText(/apellido/i), "García");
    await userEvent.type(screen.getByLabelText(/contraseña/i), "password123");

    await userEvent.click(screen.getByRole("button", { name: /crear usuario/i }));

    await waitFor(() => {
      expect(screen.getByText("Email inválido")).toBeInTheDocument();
    });

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("7.1 triangulación: email con formato inválido → muestra 'Email inválido'", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    await userEvent.type(screen.getByLabelText(/nombre/i), "Juan");
    await userEvent.type(screen.getByLabelText(/apellido/i), "García");
    await userEvent.type(screen.getByLabelText(/email/i), "no-es-un-email");
    await userEvent.type(screen.getByLabelText(/contraseña/i), "password123");

    await userEvent.click(screen.getByRole("button", { name: /crear usuario/i }));

    await waitFor(() => {
      expect(screen.getByText("Email inválido")).toBeInTheDocument();
    });

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("7.2: datos válidos → llama a onSubmit con los datos correctos", async () => {
    const onSubmit = vi.fn();
    renderForm(onSubmit);

    await userEvent.type(screen.getByLabelText(/nombre/i), "Juan");
    await userEvent.type(screen.getByLabelText(/apellido/i), "García");
    await userEvent.type(screen.getByLabelText(/email/i), "juan@test.com");
    await userEvent.type(screen.getByLabelText(/contraseña/i), "password123");

    await userEvent.click(screen.getByRole("button", { name: /crear usuario/i }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalled();
      // RHF calls onSubmit(data, event) — check only the first arg
      const [firstCallData] = onSubmit.mock.calls[0] as [Record<string, string>];
      expect(firstCallData).toMatchObject({
        nombre: "Juan",
        apellido: "García",
        email: "juan@test.com",
        password: "password123",
      });
    });
  });
});
