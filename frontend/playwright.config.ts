import { defineConfig } from "@playwright/test";

// Runs against the full stack (docker compose up) with demo data loaded.
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080" },
});
