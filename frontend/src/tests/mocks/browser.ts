/**
 * tests/mocks/browser.ts — MSW browser worker (for dev use with Vite).
 *
 * Import this in main.tsx with:
 *   if (import.meta.env.DEV) { const { worker } = await import('./tests/mocks/browser'); worker.start(); }
 */
import { setupWorker } from "msw/browser";
import { handlers } from "./handlers";

export const worker = setupWorker(...handlers);
