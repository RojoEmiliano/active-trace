/**
 * tests/apiInterceptor.test.ts — Tests for Axios JWT interceptor behavior.
 *
 * TDD:
 *   9.9: interceptor retries original request with new token after 401
 *   9.10: concurrent 401s call /auth/refresh only once
 */
import { describe, it, expect, beforeEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "./mocks/server";
import { apiClient, setTokens, clearTokens, getAccessToken } from "@/shared/services/api";

beforeEach(() => {
  clearTokens();
});

// ---------------------------------------------------------------------------
// 9.9: Interceptor retries request with new token after 401
// ---------------------------------------------------------------------------

describe("apiInterceptor — transparent refresh on 401", () => {
  it("retries the original request with the new access token after a 401", async () => {
    setTokens("expired-token", "mock-refresh-token");

    let refreshCalled = false;
    let requestCount = 0;

    // First call to /api/test returns 401; after refresh, returns 200
    server.use(
      http.get("http://localhost:8000/api/test", ({ request }) => {
        requestCount++;
        const auth = request.headers.get("Authorization") ?? "";
        if (auth.includes("expired-token")) {
          return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
        }
        return HttpResponse.json({ data: "success" });
      }),
      http.post("http://localhost:8000/api/auth/refresh", () => {
        refreshCalled = true;
        return HttpResponse.json({
          access_token: "new-access-token",
          refresh_token: "new-refresh-token",
          token_type: "bearer",
        });
      })
    );

    const response = await apiClient.get("/api/test");

    expect(response.data).toEqual({ data: "success" });
    expect(refreshCalled).toBe(true);
    expect(getAccessToken()).toBe("new-access-token");
    // Original + retry = 2 requests to /api/test
    expect(requestCount).toBe(2);
  });
});

// ---------------------------------------------------------------------------
// 9.10: Concurrent 401s call /auth/refresh only once
// ---------------------------------------------------------------------------

describe("apiInterceptor — concurrent 401 deduplification", () => {
  it("calls /auth/refresh only once when multiple requests get 401 simultaneously", async () => {
    setTokens("expired-token", "mock-refresh-token");

    let refreshCallCount = 0;

    server.use(
      http.get("http://localhost:8000/api/concurrent", ({ request }) => {
        const auth = request.headers.get("Authorization") ?? "";
        if (auth.includes("expired-token")) {
          return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
        }
        return HttpResponse.json({ data: "ok" });
      }),
      http.post("http://localhost:8000/api/auth/refresh", async () => {
        refreshCallCount++;
        // Simulate slight delay to make concurrency visible
        await new Promise((resolve) => setTimeout(resolve, 20));
        return HttpResponse.json({
          access_token: "new-access-token",
          refresh_token: "new-refresh-token",
          token_type: "bearer",
        });
      })
    );

    // Fire 3 concurrent requests, all hitting 401 simultaneously
    const [r1, r2, r3] = await Promise.all([
      apiClient.get("/api/concurrent"),
      apiClient.get("/api/concurrent"),
      apiClient.get("/api/concurrent"),
    ]);

    expect(r1.data).toEqual({ data: "ok" });
    expect(r2.data).toEqual({ data: "ok" });
    expect(r3.data).toEqual({ data: "ok" });

    // CRITICAL: only ONE refresh call despite three 401s
    expect(refreshCallCount).toBe(1);
  });
});
