import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const backend = `http://127.0.0.1:${process.env.PM_PORT ?? "8765"}`;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: { __EDITION__: JSON.stringify("desktop"), __APP_VERSION__: JSON.stringify(process.env.npm_package_version ?? "dev") },
  server: {
    host: "127.0.0.1",
    port: Number(process.env.PM_DEV_PORT ?? 5173),
    strictPort: true,
    proxy: { "/api": { target: backend, ws: true } },
  },
  build: { assetsInlineLimit: 0, chunkSizeWarningLimit: 700 },
  test: { environment: "jsdom", include: ["tests/unit/**/*.test.{ts,tsx}"], setupFiles: ["tests/unit/setup.ts"] },
});
