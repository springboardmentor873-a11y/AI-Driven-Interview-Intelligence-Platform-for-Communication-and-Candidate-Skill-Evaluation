import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 240000,
  use: {
    baseURL: "http://127.0.0.1:5173",
    headless: true,
  },
});
