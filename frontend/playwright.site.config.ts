import { defineConfig } from "@playwright/test";

/** The production files of the website, in a subfolder like on GitHub Pages. Run npm run site:build first. */
export default defineConfig({
  testDir: "tests/site",
  timeout: 90_000,
  expect: { timeout: 45_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:4181/privacy-mirror/",
    ...(process.env.PM_E2E_CHANNEL ? { channel: process.env.PM_E2E_CHANNEL } : {}),
    viewport: { width: 1440, height: 900 },
  },
  webServer: { command: "node tests/site/server.mjs 4181", url: "http://127.0.0.1:4181/privacy-mirror/", reuseExistingServer: false },
});
