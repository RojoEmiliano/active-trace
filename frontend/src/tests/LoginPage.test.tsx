/**
 * tests/LoginPage.test.tsx — Tests for LoginPage component.
 *
 * TDD cycle:
 *   RED: write tests before implementation exists
 *   GREEN: implementation makes tests pass
 *   TRIANGULATE: multiple cases (render, error, success)
 */
import { describe, it, expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "./renderWithProviders";
import { LoginPage } from "@/features/auth/pages/LoginPage";

// -----------------------------------------------------------------------
// 9.4: LoginPage renders form with email, password, submit
// -----------------------------------------------------------------------

describe("LoginPage — render", () => {
  it("renders email field, password field, and submit button", () => {
    renderWithProviders(<LoginPage />);

    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/contraseña/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /ingresar/i })).toBeInTheDocument();
  });

  it("renders the forgot password link", () => {
    renderWithProviders(<LoginPage />);
    expect(screen.getByRole("link", { name: /olvidaste/i })).toBeInTheDocument();
  });
});

// -----------------------------------------------------------------------
// 9.5: LoginPage shows inline error on 401
// -----------------------------------------------------------------------

describe("LoginPage — 401 error", () => {
  it("shows inline error when API returns 401", async () => {
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    await user.type(screen.getByLabelText(/email/i), "wrong@test.com");
    await user.type(screen.getByLabelText(/contraseña/i), "wrongpass");
    await user.click(screen.getByRole("button", { name: /ingresar/i }));

    await waitFor(() => {
      expect(screen.getByText(/credenciales inválidas/i)).toBeInTheDocument();
    });
  });
});

// -----------------------------------------------------------------------
// 9.5 triangulate: Zod validation prevents submit with invalid email
// -----------------------------------------------------------------------

describe("LoginPage — form validation", () => {
  it("shows email format error without HTTP request when email is invalid", async () => {
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    await user.type(screen.getByLabelText(/email/i), "not-an-email");
    await user.type(screen.getByLabelText(/contraseña/i), "somepassword");
    await user.click(screen.getByRole("button", { name: /ingresar/i }));

    await waitFor(() => {
      expect(screen.getByText(/email válido/i)).toBeInTheDocument();
    });
    // No API error should appear — validation fired client-side
    expect(screen.queryByText(/credenciales inválidas/i)).not.toBeInTheDocument();
  });
});
