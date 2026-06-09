/**
 * tests/mocks/server.ts — MSW Node server for Vitest (jsdom environment).
 */
import { setupServer } from "msw/node";
import { handlers } from "./handlers";

export const server = setupServer(...handlers);
