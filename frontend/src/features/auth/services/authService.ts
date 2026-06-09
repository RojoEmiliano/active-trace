/**
 * features/auth/services/authService.ts — Auth API functions.
 *
 * All functions use the centralised Axios client from shared/services/api.
 * Types come from features/auth/types/index.ts.
 */
import { apiClient } from "@/shared/services/api";
import type { TokenPair, MfaChallengeResponse } from "../types";

// ---------------------------------------------------------------------------
// Login
// ---------------------------------------------------------------------------

export async function loginWithPassword(
  email: string,
  password: string
): Promise<TokenPair | MfaChallengeResponse> {
  const res = await apiClient.post<TokenPair | MfaChallengeResponse>(
    "/api/auth/login",
    { email, password }
  );
  return res.data;
}

// ---------------------------------------------------------------------------
// 2FA
// ---------------------------------------------------------------------------

export async function verifyMfa(
  mfaToken: string,
  totpCode: string
): Promise<TokenPair> {
  const res = await apiClient.post<TokenPair>("/api/auth/2fa/verify", {
    mfa_token: mfaToken,
    totp_code: totpCode,
  });
  return res.data;
}

// ---------------------------------------------------------------------------
// Refresh
// ---------------------------------------------------------------------------

export async function refreshToken(currentRefreshToken: string): Promise<TokenPair> {
  const res = await apiClient.post<TokenPair>("/api/auth/refresh", {
    refresh_token: currentRefreshToken,
  });
  return res.data;
}

// ---------------------------------------------------------------------------
// Logout
// ---------------------------------------------------------------------------

export async function logoutSession(currentRefreshToken: string): Promise<void> {
  await apiClient.post("/api/auth/logout", {
    refresh_token: currentRefreshToken,
  });
}

// ---------------------------------------------------------------------------
// Password reset
// ---------------------------------------------------------------------------

export async function requestPasswordReset(email: string): Promise<void> {
  await apiClient.post("/api/auth/forgot", { email });
}

export async function confirmPasswordReset(
  token: string,
  newPassword: string
): Promise<void> {
  await apiClient.post("/api/auth/reset", {
    token,
    new_password: newPassword,
  });
}
