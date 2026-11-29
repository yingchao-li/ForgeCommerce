import { defineConfig, devices } from "@playwright/test"

// The stack is started outside Playwright (docker compose up, or infrastructure/scripts/local-stack.sh).
export default defineConfig({
  testDir: "./specs",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false, // the specs share one seeded database and one fault-injectable ERP simulator
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: { baseURL: process.env.STOREFRONT_URL ?? "http://localhost:3000", trace: "retain-on-failure", screenshot: "only-on-failure", colorScheme: "light" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
})
