/**
 * tests/setup.ts — Vitest global test setup.
 *
 * - Extends expect with jest-dom matchers
 * - Starts MSW server before all tests, resets handlers after each, stops after all
 */
import "@testing-library/jest-dom";
import { afterAll, afterEach, beforeAll } from "vitest";
import { server } from "./mocks/server";

beforeAll(() => server.listen({ onUnhandledRequest: "warn" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
