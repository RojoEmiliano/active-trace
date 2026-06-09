/**
 * tests/SessionProvider.test.tsx — Tests for SessionContext / SessionProvider.
 *
 * TDD:
 *   9.6: login() sets isAuthenticated to true after success
 */
import { describe, it, expect } from "vitest";
import { renderHook, act, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import { useSession } from "@/features/auth/hooks/useSession";
import { clearTokens } from "@/shared/services/api";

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
  it("isAuthenticated is false initially", () => {
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });
    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("login with valid credentials sets isAuthenticated = true", async () => {
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    await act(async () => {
      await result.current.login("valid@test.com", "password123");
    });

    await waitFor(() => {
      expect(result.current.isAuthenticated).toBe(true);
    });
    expect(result.current.user?.email).toBe("valid@test.com");
    expect(result.current.permissions).toContain("alumnos:ver");

    // Cleanup
    clearTokens();
  });

  it("login with invalid credentials keeps isAuthenticated = false", async () => {
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    await expect(
      act(async () => {
        await result.current.login("bad@test.com", "wrongpass");
      })
    ).rejects.toBeDefined();

    expect(result.current.isAuthenticated).toBe(false);
  });
});
