/**
 * tests/apiInterceptor.test.ts — Tests for Axios JWT interceptor behavior.
 *
 * ADR-004 (jwt-storage-y-csrf): tokens are stored in HttpOnly cookies — not
 * accessible from JavaScript. These tests verify that:
 *   - 9.9: interceptor retries original request transparently after a 401
 *          (no token reading needed — the browser sends cookies automatically)
 *   - 9.10: concurrent 401s call /auth/refresh only once
 *
 * Cookie-based auth in JSDOM (Vitest): withCredentials does not simulate real
 * browser cookie jars in JSDOM. Instead we rely on MSW to simulate the behavior:
 * the refresh endpoint returns 200 and the retry request succeeds because the
 * handler checks by request count / state rather than token presence.
 */
import { describe, it, expect, beforeEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "./mocks/server";
import { apiClient, clearTokens } from "@/shared/services/api";

beforeEach(() => {
  // clearTokens is a no-op in cookie mode, but kept for symmetry with prior tests
  clearTokens();
});

// ---------------------------------------------------------------------------
// 9.9: Interceptor retries request transparently after 401
// ---------------------------------------------------------------------------

describe("apiInterceptor — transparent refresh on 401", () => {
  it("retries the original request after a 401 triggers a refresh", async () => {
    let refreshCalled = false;
    let requestCount = 0;

    // First call to /api/test returns 401; after refresh, returns 200.
    // With cookie-based auth, "who is authenticated" is determined server-side
    // by the cookie — in tests, we simulate it by counting requests.
    server.use(
      http.get("http://localhost:8000/api/test", () => {
        requestCount++;
        if (requestCount === 1) {
          // Simulate expired cookie on first attempt
          return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
        }
        // After refresh, new cookie is set — backend accepts the request
        return HttpResponse.json({ data: "success" });
      }),
      http.post("http://localhost:8000/api/auth/refresh", () => {
        refreshCalled = true;
        // Backend sets new cookies via Set-Cookie (simulated by returning 200)
        return HttpResponse.json({}, { status: 200 });
      })
    );

    const response = await apiClient.get("/api/test");

    expect(response.data).toEqual({ data: "success" });
    expect(refreshCalled).toBe(true);
    // Original + retry = 2 requests to /api/test
    expect(requestCount).toBe(2);
  });
});

// ---------------------------------------------------------------------------
// 9.10: Concurrent 401s call /auth/refresh only once
// ---------------------------------------------------------------------------

describe("apiInterceptor — concurrent 401 deduplification", () => {
  it("calls /auth/refresh only once when multiple requests get 401 simultaneously", async () => {
    let refreshCallCount = 0;
    let requestCount = 0;

    server.use(
      http.get("http://localhost:8000/api/concurrent", () => {
        requestCount++;
        // First 3 requests (concurrent) get 401; subsequent retries get 200
        if (requestCount <= 3) {
          return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
        }
        return HttpResponse.json({ data: "ok" });
      }),
      http.post("http://localhost:8000/api/auth/refresh", async () => {
        refreshCallCount++;
        // Simulate slight delay to make concurrency visible
        await new Promise((resolve) => setTimeout(resolve, 20));
        return HttpResponse.json({}, { status: 200 });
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
