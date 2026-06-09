/**
 * features/auth/components/SessionProvider.tsx — Session state provider.
 *
 * Manages: user profile, permissions, isAuthenticated flag.
 * Exposes: login(), logout(), completeMfa(), setTokens() via SessionContext.
 *
 * Token storage: ONLY in memory via shared/services/api (D-01).
 * Session loss on F5 is intentional (see design.md D-01 rationale).
 */
import { useState, useCallback, type ReactNode } from "react";
import {
  setTokens as _setTokens,
  clearTokens,
  getRefreshToken,
} from "@/shared/services/api";
import { loginWithPassword, logoutSession, verifyMfa } from "../services/authService";
import { getCurrentUser } from "../services/userService";
import { SessionContext } from "../hooks/useSession";
import type { UserProfile, LoginResult } from "../types";

interface Props {
  children: ReactNode;
}

export function SessionProvider({ children }: Props) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const permissions = user?.permissions ?? [];
  const isAuthenticated = user !== null;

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

        const pair = result as { access_token: string; refresh_token: string };
        _setTokens(pair.access_token, pair.refresh_token);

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
        const pair = await verifyMfa(mfaToken, totpCode);
        _setTokens(pair.access_token, pair.refresh_token);

        const profile = await getCurrentUser();
        setUser(profile);
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  const logout = useCallback(async (): Promise<void> => {
    const rt = getRefreshToken();
    if (rt) {
      // Best-effort — ignore network errors (spec: logout must work even if request fails)
      try {
        await logoutSession(rt);
      } catch {
        // ignore
      }
    }
    clearTokens();
    setUser(null);
  }, []);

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
