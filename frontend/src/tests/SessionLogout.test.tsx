/**
 * tests/SessionLogout.test.tsx — Tests for SessionProvider logout behavior.
 *
 * TDD:
 *   9.7: logout() clears isAuthenticated and user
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
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import { useSession } from "@/features/auth/hooks/useSession";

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
    const { result } = renderHook(() => useSession(), {
      wrapper: createWrapper(),
    });

    await act(async () => {
      await result.current.login("valid@test.com", "password123");
    });
    await waitFor(() => expect(result.current.isAuthenticated).toBe(true));

    await act(async () => {
      await result.current.logout();
    });

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });
});
