import { defineConfig } from "@playwright/test";

// Start Django, Flask, the worker and Vite first.
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  use: { baseURL: "http://localhost:5173", trace: "retain-on-failure" },
});
