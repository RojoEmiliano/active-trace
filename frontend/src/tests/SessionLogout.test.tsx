/**
 * tests/SessionLogout.test.tsx — Tests for SessionProvider logout behavior.
 *
 * TDD:
 *   9.7: logout() clears isAuthenticated and user
 *
 * ADR-004 (jwt-storage-y-csrf): SessionProvider hydrates via GET /api/auth/me.
 * The default MSW handler returns 401 (no session). This test overrides it to
 * return a profile so login() succeeds and we can then test logout().
 *
 * Note: Kept in a separate file from the login tests because React 18's concurrent
 * scheduler retains pending work after an `act()` rejection, which can prevent
 * subsequent renderHook calls in the same file from completing their initial render.
 */
import { describe, it, expect } from "vitest";
import { renderHook, act, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { http, HttpResponse } from "msw";
import { server } from "./mocks/server";
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import { useSession } from "@/features/auth/hooks/useSession";
import { BASE_URL } from "./config";

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <SessionProvider>{children}</SessionProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );
  };
}

describe("SessionProvider — logout flow", () => {
  it("logout clears isAuthenticated and user", async () => {
    // Override /api/auth/me to return a profile so login() and mount hydration succeed.
    server.use(
      http.get(`${BASE_URL}/api/auth/me`, () => {
        return HttpResponse.json({
          id: "00000000-0000-0000-0000-000000000001",
          email: "valid@test.com",
          nombre: "Test User",
          roles: ["docente"],
          permissions: ["alumnos:ver"],
        });
      })
    );

    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    // Wait for mount hydration (profile loaded → isAuthenticated=true)
    await waitFor(() => expect(result.current.isAuthenticated).toBe(true));

    await act(async () => {
      await result.current.logout();
    });

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });
});
