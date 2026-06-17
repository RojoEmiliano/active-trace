/**
 * features/auth/components/SessionProvider.tsx — Session state provider.
 *
 * Manages: user profile, permissions, isAuthenticated flag.
 * Exposes: login(), logout(), completeMfa(), setTokens() via SessionContext.
 *
 * ADR-004 (jwt-storage-y-csrf): tokens are stored in HttpOnly cookies set by the
 * backend — not accessible from JavaScript. Session hydration on mount is done via
 * GET /api/auth/me: if the browser has a valid access_token cookie, the request
 * succeeds and the user profile is loaded; otherwise isAuthenticated stays false.
 *
 * setTokens() is kept in the context interface for backward compatibility but is
 * a no-op — the backend sets cookies via Set-Cookie headers automatically.
 */
import { useState, useCallback, useEffect, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  setTokens as _setTokens,
  clearTokens,
} from "@/shared/services/api";
import { loginWithPassword, logoutSession, verifyMfa } from "../services/authService";
import { getCurrentUser } from "../services/userService";
import { SessionContext } from "../hooks/useSession";
import type { UserProfile, LoginResult } from "../types";

interface Props {
  children: ReactNode;
}

export function SessionProvider({ children }: Props) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const permissions = user?.permissions ?? [];
  const isAuthenticated = user !== null;

  // Hydrate session on mount by calling GET /api/auth/me.
  // If the browser has a valid access_token cookie, the request succeeds and
  // the user profile is loaded. If not (no cookie, expired, or invalid), the
  // request returns 401 and isAuthenticated stays false.
  // No token is read from JavaScript storage — cookies are HttpOnly.
  useEffect(() => {
    getCurrentUser()
      .then(setUser)
      .catch(() => {
        // 401 or network error — no active session, stay unauthenticated
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  // setTokens is a no-op kept for interface compatibility (ADR-004).
  const setTokens = useCallback(
    (accessToken: string, refreshToken?: string) => {
      _setTokens(accessToken, refreshToken);
    },
    []
  );

  const login = useCallback(
    async (email: string, password: string): Promise<LoginResult> => {
      setIsLoading(true);
      try {
        const result = await loginWithPassword(email, password);

        if ("mfa_required" in result && result.mfa_required === true) {
          return { success: false, mfaRequired: true, mfaToken: result.mfa_token };
        }

        // Backend has set HttpOnly cookies via Set-Cookie headers.
        // Load the user profile via /api/auth/me (cookie is sent automatically).
        const profile = await getCurrentUser();
        setUser(profile);

        return { success: true };
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  const completeMfa = useCallback(
    async (mfaToken: string, totpCode: string): Promise<void> => {
      setIsLoading(true);
      try {
        // verifyMfa calls /api/auth/2fa/verify — backend sets HttpOnly cookies.
        await verifyMfa(mfaToken, totpCode);

        // Load the user profile via /api/auth/me (cookie is sent automatically).
        const profile = await getCurrentUser();
        setUser(profile);
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  const logout = useCallback(async (): Promise<void> => {
    // Call /api/auth/logout — backend clears the HttpOnly cookies via Set-Cookie.
    // Best-effort: ignore network errors (spec: logout must work even if request fails).
    try {
      await logoutSession();
    } catch {
      // ignore
    }
    clearTokens(); // no-op, but signals intent at call sites
    setUser(null);
    // Clear all cached query data so the next user starts with a fresh cache.
    // Without this, staleTime=5min means a new login sees the previous user's data.
    queryClient.clear();
  }, [queryClient]);

  return (
    <SessionContext.Provider
      value={{
        user,
        permissions,
        isAuthenticated,
        isLoading,
        login,
        logout,
        completeMfa,
        setTokens,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}
