/**
 * tests/RequireAuth.test.tsx — Tests for RequireAuth guard.
 *
 * TDD:
 *   9.7: RequireAuth redirects to /login when no session
 *   9.8: RequireAuth redirects to /forbidden when missing permission
 */
import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import { render } from "@testing-library/react";
import { type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { SessionContext } from "@/features/auth/hooks/useSession";
import { RequireAuth } from "@/shared/components/RequireAuth";
import type { SessionContextType, UserProfile } from "@/features/auth/types";

// ---------------------------------------------------------------------------
// Helper: render with a pre-set session context value
// ---------------------------------------------------------------------------

function renderWithSession(
  sessionValue: Partial<SessionContextType>,
  element: ReactNode,
  initialPath = "/"
) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });

  const defaultSession: SessionContextType = {
    user: null,
    permissions: [],
    isAuthenticated: false,
    isLoading: false,
    login: async () => ({ success: true as const }),
    logout: async () => {},
    completeMfa: async () => {},
    setTokens: () => {},
    ...sessionValue,
  };

  return render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={defaultSession}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/login" element={<div>Login Page</div>} />
            <Route path="/forbidden" element={<div>Forbidden Page</div>} />
            <Route path="/" element={element} />
            <Route path="/protected" element={element} />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>
  );
}

// ---------------------------------------------------------------------------
// 9.7: Redirects to /login when no session
// ---------------------------------------------------------------------------

describe("RequireAuth — no session", () => {
  it("redirects to /login when user is not authenticated", () => {
    renderWithSession(
      { isAuthenticated: false, isLoading: false },
      <RequireAuth>
        <div>Protected Content</div>
      </RequireAuth>,
      "/protected"
    );

    expect(screen.getByText("Login Page")).toBeInTheDocument();
    expect(screen.queryByText("Protected Content")).not.toBeInTheDocument();
  });

  it("renders children when user is authenticated", () => {
    const user: UserProfile = {
      id: "uuid-1",
      email: "user@test.com",
      nombre: "User",
      roles: ["docente"],
      permissions: ["alumnos:ver"],
    };

    renderWithSession(
      { isAuthenticated: true, user, permissions: ["alumnos:ver"], isLoading: false },
      <RequireAuth>
        <div>Protected Content</div>
      </RequireAuth>
    );

    expect(screen.getByText("Protected Content")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// 9.8: Redirects to /forbidden when missing permission
// ---------------------------------------------------------------------------

describe("RequireAuth — permission check", () => {
  const user: UserProfile = {
    id: "uuid-1",
    email: "user@test.com",
    nombre: "User",
    roles: ["docente"],
    permissions: ["materias:ver"],
  };

  it("redirects to /forbidden when required permission is missing", () => {
    renderWithSession(
      { isAuthenticated: true, user, permissions: ["materias:ver"], isLoading: false },
      <RequireAuth permission="alumnos:ver">
        <div>Alumnos Page</div>
      </RequireAuth>
    );

    expect(screen.getByText("Forbidden Page")).toBeInTheDocument();
    expect(screen.queryByText("Alumnos Page")).not.toBeInTheDocument();
  });

  it("renders children when user has the required permission", () => {
    renderWithSession(
      { isAuthenticated: true, user, permissions: ["materias:ver"], isLoading: false },
      <RequireAuth permission="materias:ver">
        <div>Materias Page</div>
      </RequireAuth>
    );

    expect(screen.getByText("Materias Page")).toBeInTheDocument();
  });
});
