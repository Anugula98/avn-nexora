import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// The e2e stack (scripts/e2e_stack.py) serves everything from http://localhost:3000: PostgreSQL,
// Redis, Django, the Celery worker and the Next.js build, with demo data and fake payment and
// courier providers. Playwright starts it unless one is already running (local development).
const baseURL = process.env.PLAYWRIGHT_BASE_URL || "http://localhost:3000";
// Absolute and quoted: on Windows the command runs through cmd.exe, which cannot run "../venv/...".
const python = process.env.E2E_PYTHON ? `"${path.resolve(process.env.E2E_PYTHON)}"` : "python";
const stackScript = `"${path.resolve(__dirname, "..", "scripts", "e2e_stack.py")}"`;

// Key journeys repeated in every browser and at every width.
const keyJourneys = /journeys[\\/](purchase|support|custom-print)\.spec\.ts|security\.spec\.ts/;
const tablet = { width: 820, height: 1180 };
const phone = { width: 390, height: 844 };

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: process.env.CI ? 2 : 3,
  retries: 0, // a journey must pass first time: retries would hide flakiness
  // In CI, stop early and still write reports: after 10 failures, or before the step's time limit.
  maxFailures: process.env.CI ? 10 : 0,
  globalTimeout: process.env.CI ? 45 * 60_000 : 0,
  reporter: process.env.CI ? [["list"], ["github"], ["html", { open: "never" }], ["json", { outputFile: "test-results/results.json" }]] : "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  webServer: process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: `${python} ${stackScript} ${process.env.E2E_STACK_ARGS ?? ""}`,
        url: `${baseURL}/api/v1/catalog/products/`,
        reuseExistingServer: !process.env.CI,
        timeout: 20 * 60_000,
        // Without this Playwright SIGKILLs the stack, which cannot then stop Django, the worker and
        // Next.js (they run in their own process groups). They kept the output pipe open and the
        // run hung for 45 minutes after the last test on Linux. Ignored on Windows.
        gracefulShutdown: { signal: "SIGTERM", timeout: 60_000 },
        stdout: "pipe",
        stderr: "pipe",
      },
  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    { name: "chromium", use: { ...devices["Desktop Chrome"] }, dependencies: ["setup"] },
    ...[
      { name: "chromium-tablet", use: { ...devices["Desktop Chrome"], viewport: tablet } },
      { name: "chromium-mobile", use: { ...devices["Pixel 7"] } },
      { name: "firefox", use: { ...devices["Desktop Firefox"] } },
      { name: "firefox-tablet", use: { ...devices["Desktop Firefox"], viewport: tablet } },
      { name: "firefox-mobile", use: { ...devices["Desktop Firefox"], viewport: phone } },
      { name: "webkit", use: { ...devices["Desktop Safari"] } },
      { name: "webkit-tablet", use: { ...devices["iPad (gen 7)"] } },
      { name: "webkit-mobile", use: { ...devices["iPhone 14"] } },
    ].map((project) => ({ ...project, testMatch: keyJourneys, dependencies: ["setup"] })),
  ],
});
