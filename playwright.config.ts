import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: process.env.TEST_URL || "http://127.0.0.1:3000",
    channel: process.env.BROWSER_CHANNEL || "msedge",
  },
  timeout: 50000,
  workers: 1,
});
