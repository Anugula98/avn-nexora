import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    globals: true,
    exclude: ["**/node_modules/**", "**/e2e/**"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/__tests__/**", "src/test/**", "src/services/generated/**", "src/services/contract/**", "src/**/*.d.ts"],
      reporter: ["text-summary", "json-summary", "html"],
      reportsDirectory: "./coverage",
      // Starting floor from the first measured run (F2, 2026-12-10): 26.66 / 25.82 / 20.69 / 27.24.
      // Raised after A2 (2026-12-14): 36.96 / 38.65 / 30.36 / 36.91.
      // Raise these as coverage grows; never lower them to make CI pass.
      thresholds: { statements: 36, branches: 38, functions: 30, lines: 36 },
    },
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
});
