import { defineConfig } from "vitest/config";
import path from "path";

// Fixed so that date tests give the same result on any computer.
process.env.TZ = "America/Argentina/Buenos_Aires";

export default defineConfig({
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/tests/setup.ts"],
    coverage: {
      provider: "v8",
      include: ["src/features/**"],
      reporter: ["text", "lcov"],
    },
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
});
