/**
 * tests/SessionProvider.test.tsx — Tests for SessionContext / SessionProvider.
 *
 * TDD:
 *   9.6: login() sets isAuthenticated to true after success
 *
 * ADR-004 (jwt-storage-y-csrf): SessionProvider now hydrates via GET /api/auth/me
 * on mount instead of reading from sessionStorage. The default MSW handler for
 * /api/auth/me returns 401 (no active session). Tests that exercise post-login
 * flows override the handler via server.use() to return a profile.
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
import { clearTokens } from "@/shared/services/api";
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

// -----------------------------------------------------------------------
// 9.6: Successful login sets isAuthenticated = true
// -----------------------------------------------------------------------

describe("SessionProvider — login flow", () => {
  it("isAuthenticated is false initially", async () => {
    // Default /api/auth/me handler returns 401 (no active session).
    // The SessionProvider mount effect will call getCurrentUser() and receive
    // a 401, keeping isAuthenticated=false after loading completes.
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    // Synchronous initial state: not yet hydrated
    expect(result.current.isLoading).toBe(true);
    expect(result.current.isAuthenticated).toBe(false);

    // After hydration completes: still false (401 from /api/auth/me)
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });
    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("login with valid credentials sets isAuthenticated = true", async () => {
    // Override /api/auth/me to return a profile for this test.
    // This simulates: after /api/auth/login sets the HttpOnly cookie, the
    // subsequent GET /api/auth/me call (inside login()) succeeds.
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

    // Wait for mount hydration to complete (getCurrentUser() → profile → isAuthenticated=true)
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    // Already authenticated from mount hydration (cookie is present in this override)
    // or we explicitly trigger login:
    await act(async () => {
      await result.current.login("valid@test.com", "password123");
    });

    await waitFor(() => {
      expect(result.current.isAuthenticated).toBe(true);
    });
    expect(result.current.user?.email).toBe("valid@test.com");
    expect(result.current.permissions).toContain("alumnos:ver");

    // Cleanup (no-op in cookie mode, but kept for intent clarity)
    clearTokens();
  });

  it("login with invalid credentials keeps isAuthenticated = false", async () => {
    // Default /api/auth/me handler returns 401 (no active session).
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    // Wait for mount hydration to complete (401 → isAuthenticated=false)
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    await expect(
      act(async () => {
        await result.current.login("bad@test.com", "wrongpass");
      })
    ).rejects.toBeDefined();

    expect(result.current.isAuthenticated).toBe(false);
  });
});
