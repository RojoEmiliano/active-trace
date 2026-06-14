/**
 * tests/utils.ts — Shared test utility functions.
 *
 * Centralizes reusable test helpers so they are defined once and imported
 * wherever needed. The canonical QueryClient config lives here.
 */
import { QueryClient } from "@tanstack/react-query";

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}
