/**
 * shared/services/api.ts — Centralised Axios client with HttpOnly cookie auth.
 *
 * ADR-004 (jwt-storage-y-csrf): tokens are stored in HttpOnly cookies set by the
 * backend. The browser sends them automatically on every request — no manual token
 * management needed in JavaScript.
 *
 * Key changes from the sessionStorage implementation:
 *   - withCredentials: true → browser sends cookies automatically.
 *   - Request interceptor removed (no token to read/attach manually).
 *   - Response interceptor calls /api/auth/refresh; the browser sends the
 *     refresh_token cookie automatically and receives new cookies in the response.
 *   - setTokens / clearTokens → no-ops (kept to avoid breaking call sites during
 *     transition; callers that still invoke them are harmless).
 *   - getAccessToken / getRefreshToken → always return null (tokens are in HttpOnly
 *     cookies, not accessible from JS by design).
 *   - Concurrent 401s share a single refreshPromise to avoid multiple refresh calls.
 */
import axios, { type InternalAxiosRequestConfig } from "axios";

// ---------------------------------------------------------------------------
// No-op token store — tokens live in HttpOnly cookies set by the backend.
// These functions are kept as exports so existing call sites compile without
// changes during the migration. They have no effect on cookie storage.
// ---------------------------------------------------------------------------

/** @deprecated Tokens are stored in HttpOnly cookies. This is a no-op. */
export function setTokens(_accessToken: string, _refreshToken?: string): void {
  // no-op: cookies are set by the backend via Set-Cookie headers
}

/** @deprecated Tokens are stored in HttpOnly cookies. This is a no-op. */
export function clearTokens(): void {
  // no-op: cookies are cleared by calling POST /api/auth/logout
}

/** @deprecated Tokens are in HttpOnly cookies — not accessible from JS. Always returns null. */
export function getAccessToken(): string | null {
  return null;
}

/** @deprecated Tokens are in HttpOnly cookies — not accessible from JS. Always returns null. */
export function getRefreshToken(): string | null {
  return null;
}

// ---------------------------------------------------------------------------
// Axios client
// ---------------------------------------------------------------------------

const baseURL: string = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
  // CRITICAL: send HttpOnly cookies on every request (ADR-004 Opción C)
  withCredentials: true,
});

// ---------------------------------------------------------------------------
// Response interceptor: transparent refresh on 401
// ---------------------------------------------------------------------------

// Shared promise so concurrent 401s trigger only ONE refresh call.
let refreshPromise: Promise<void> | null = null;

interface RetryConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    const axiosError = error as {
      response?: { status: number };
      config?: RetryConfig;
    };

    const status = axiosError.response?.status;
    const config = axiosError.config as RetryConfig | undefined;

    // Only handle 401 on non-retry requests
    if (status === 401 && config && !config._retry) {
      config._retry = true;

      try {
        if (!refreshPromise) {
          refreshPromise = _doRefresh().finally(() => {
            refreshPromise = null;
          });
        }

        // Wait for the refresh to complete (new cookies set by backend response)
        await refreshPromise;

        // Retry the original request — the browser now sends the new access_token cookie
        return apiClient(config);
      } catch {
        // Refresh failed — redirect to login, but only if not already there.
        // Guarding against /login prevents an infinite reload loop when the
        // SessionProvider hydrates on mount and has no active session yet.
        if (
          typeof window !== "undefined" &&
          !import.meta.env.VITEST &&
          window.location.pathname !== "/login"
        ) {
          window.location.href = "/login";
        }
        return Promise.reject(error);
      }
    }

    return Promise.reject(error);
  }
);

// ---------------------------------------------------------------------------
// Internal refresh helper
// ---------------------------------------------------------------------------

async function _doRefresh(): Promise<void> {
  // Use a plain axios call (NOT apiClient) to avoid interceptor loops.
  // withCredentials: true is essential — the browser must send the refresh_token
  // cookie and receive the new Set-Cookie headers in the response.
  // No body is sent: the backend reads the refresh token from the HttpOnly cookie.
  await axios.post(
    `${baseURL}/api/auth/refresh`,
    null,
    { withCredentials: true }
  );
  // No tokens to read from the response body — the backend sets new cookies
  // via Set-Cookie headers, which the browser handles automatically.
}
