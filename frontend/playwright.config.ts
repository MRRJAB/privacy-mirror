import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

// The real backend, isolated: its own port, its own empty data folder, and no Ollama.
const port = Number(process.env.PM_E2E_PORT ?? 8791);
const python = process.env.PM_E2E_PYTHON ?? (process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python");

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 120_000,
  expect: { timeout: 60_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    // PM_E2E_CHANNEL=msedge or chrome uses an installed browser instead of the Playwright download.
    ...(process.env.PM_E2E_CHANNEL ? { channel: process.env.PM_E2E_CHANNEL } : {}),
    viewport: { width: 1440, height: 900 },
    launchOptions: { args: ["--auto-select-tab-capture-source-by-title=Synthetic window"] },
  },
  webServer: {
    command: `${python} -m app.main`,
    cwd: "../backend",
    url: `http://127.0.0.1:${port}/api/v1/health`,
    env: { PM_PORT: String(port), PM_DATA_DIR: join(tmpdir(), `privacy-mirror-e2e-${process.pid}`), PM_OLLAMA_URL: "http://127.0.0.1:9" },
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
