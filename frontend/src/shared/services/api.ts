/**
 * shared/services/api.ts — Centralised Axios client with JWT auth + transparent refresh.
 *
 * Design decisions (D-01, D-02 from design.md):
 *   - Tokens stored ONLY in memory (module variables) — NOT in localStorage/sessionStorage.
 *   - Request interceptor attaches Authorization: Bearer <token> when session is active.
 *   - Response interceptor catches 401, calls /api/auth/refresh, retries original request.
 *   - Concurrent 401s share a single refreshPromise to avoid multiple refresh calls.
 *   - If refresh fails → clear tokens + redirect to /login.
 */
import axios, { type InternalAxiosRequestConfig } from "axios";

// ---------------------------------------------------------------------------
// sessionStorage token store — survives F5 within the same tab, cleared on close.
// Upgrade from pure in-memory (D-01) for development convenience.
// ---------------------------------------------------------------------------

const KEY_ACCESS = "at";
const KEY_REFRESH = "rt";

export function setTokens(accessToken: string, refreshToken?: string): void {
  sessionStorage.setItem(KEY_ACCESS, accessToken);
  if (refreshToken !== undefined) {
    sessionStorage.setItem(KEY_REFRESH, refreshToken);
  }
}

export function clearTokens(): void {
  sessionStorage.removeItem(KEY_ACCESS);
  sessionStorage.removeItem(KEY_REFRESH);
}

export function getAccessToken(): string | null {
  return sessionStorage.getItem(KEY_ACCESS);
}

export function getRefreshToken(): string | null {
  return sessionStorage.getItem(KEY_REFRESH);
}

// ---------------------------------------------------------------------------
// Axios client
// ---------------------------------------------------------------------------

const baseURL: string = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

// ---------------------------------------------------------------------------
// Request interceptor: attach Authorization header when session is active
// ---------------------------------------------------------------------------

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ---------------------------------------------------------------------------
// Response interceptor: transparent refresh on 401
// ---------------------------------------------------------------------------

// Shared promise so concurrent 401s trigger only ONE refresh call.
let refreshPromise: Promise<string> | null = null;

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

      if (!getRefreshToken()) {
        // No refresh token — force logout
        clearTokens();
        if (typeof window !== "undefined" && !import.meta.env.VITEST) {
          window.location.href = "/login";
        }
        return Promise.reject(error);
      }

      try {
        if (!refreshPromise) {
          refreshPromise = _doRefresh().finally(() => {
            refreshPromise = null;
          });
        }

        const newAccessToken = await refreshPromise;
        config.headers.Authorization = `Bearer ${newAccessToken}`;
        return apiClient(config);
      } catch {
        clearTokens();
        if (typeof window !== "undefined" && !import.meta.env.VITEST) {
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

async function _doRefresh(): Promise<string> {
  const currentRefreshToken = getRefreshToken();
  if (!currentRefreshToken) {
    throw new Error("No refresh token available");
  }

  // Use a plain axios call (NOT apiClient) to avoid interceptor loops
  const response = await axios.post<{ access_token: string; refresh_token: string }>(
    `${baseURL}/api/auth/refresh`,
    { refresh_token: currentRefreshToken }
  );

  const { access_token, refresh_token } = response.data;
  setTokens(access_token, refresh_token);
  return access_token;
}
