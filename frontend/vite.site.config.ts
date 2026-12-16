/**
 * Public website and browser edition, as static files: npm run site:build, then npm run site:preview.
 *
 * PM_REPOSITORY  owner/name on GitHub, used for the links and the social metadata. GitHub Actions provides it.
 * PM_SITE_URL    public address, when it is not https://<owner>.github.io/<name>/
 */
import { copyFileSync, cpSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const here = dirname(fileURLToPath(import.meta.url));
const { version } = JSON.parse(readFileSync(resolve(here, "package.json"), "utf8")) as { version: string };
const repository = process.env.PM_REPOSITORY ?? process.env.GITHUB_REPOSITORY ?? "OWNER/privacy-mirror";
const [owner = "", name = ""] = repository.split("/");
const site = (process.env.PM_SITE_URL ?? `https://${owner.toLowerCase()}.github.io/${name}/`).replace(/\/?$/, "/");
/** The Windows package that can really be downloaded. Change it when a new release is published on GitHub, not before. */
const desktopPackage = { version: "0.1.0", size: "128 MB" };
const release = `https://github.com/${repository}/releases/download/v${desktopPackage.version}`;
const WORDS: Record<string, string> = {
  REPO: `https://github.com/${repository}`, SITE: site, VERSION: version,
  DOWNLOAD: `${release}/PrivacyMirror-${desktopPackage.version}-Windows-x64.zip`, CHECKSUMS: `${release}/SHA256SUMS.txt`,
  PACKAGE_VERSION: desktopPackage.version, PACKAGE_SIZE: desktopPackage.size,
  PACKAGE_NOTE: desktopPackage.version === version ? "" : `The Windows package is still version ${desktopPackage.version}, without the new detection of version ${version}. Use the web edition for it.`,
};

/** The published numbers come from the measurement files, so that the page cannot drift away from them. */
interface Measure { pictures?: number; images?: number; entities: number; precision: number; recall: number; critical_entities: number; critical_fully_hidden: number; latency_ms?: { median: number } }
const result = (file: string) => JSON.parse(readFileSync(resolve(here, "../benchmarks/results", file), "utf8")) as Measure & { modes: Record<string, Measure> };
const percent = (v: number) => `${(v * 100).toFixed(1)} %`;
function publish(prefix: string, m: Measure) {
  Object.assign(WORDS, {
    [`${prefix}_PRECISION`]: percent(m.precision), [`${prefix}_RECALL`]: percent(m.recall),
    [`${prefix}_CREDENTIALS`]: `${Math.round(m.critical_fully_hidden * m.critical_entities)} of ${m.critical_entities}`,
    [`${prefix}_TIME`]: m.latency_ms ? `${(m.latency_ms.median / 1000).toFixed(1)} s` : "not measured",
  });
}
const [test, pages] = [result("web_test.json"), result("web_browser_d.json")];
const desktop = result("benchmark_results.json").modes.C;
if (!desktop) throw new Error("benchmark_results.json has no default mode");
Object.assign(WORDS, { T_PICTURES: String(test.pictures), T_VALUES: String(test.entities), D_PICTURES: String(pages.pictures), D_VALUES: String(pages.entities) });
publish("TD", desktop);
publish("TW", test);
publish("DD", result("browser_set_d.json"));
publish("DW", pages);
const [finalDesktop, finalWeb] = [result("fields_final_desktop.json"), result("fields_final_web.json")];
Object.assign(WORDS, { F_PICTURES: String(finalWeb.pictures), F_VALUES: String(finalWeb.entities) });
publish("FD", finalDesktop);
publish("FW", finalWeb);

/** Files served as they are: the OCR engine from the pinned npm packages, the recorded demo, the pictures. */
function assets(): Plugin {
  const out = resolve(here, "site/public");
  const ocr = resolve(out, "app/ocr");
  const packages = resolve(here, "node_modules");
  return {
    name: "site-assets",
    buildStart() {
      mkdirSync(ocr, { recursive: true });
      copyFileSync(resolve(packages, "tesseract.js/dist/worker.min.js"), resolve(ocr, "worker.min.js"));
      for (const variant of ["lstm", "simd-lstm", "relaxedsimd-lstm"])
        copyFileSync(resolve(packages, `tesseract.js-core/tesseract-core-${variant}.wasm.js`), resolve(ocr, `tesseract-core-${variant}.wasm.js`));
      for (const language of ["eng", "fra", "deu", "ara"])
        copyFileSync(resolve(packages, `@tesseract.js-data/${language}/4.0.0_best_int/${language}.traineddata.gz`), resolve(ocr, `${language}.traineddata.gz`));
      copyFileSync(resolve(packages, "tesseract.js-core/LICENSE"), resolve(ocr, "LICENSE-Apache-2.0.txt"));
      cpSync(resolve(here, "../demo"), resolve(out, "demo"), { recursive: true });
      copyFileSync(resolve(here, "public/favicon.svg"), resolve(out, "favicon.svg"));
      copyFileSync(resolve(here, "../docs/assets/banner-linkedin.png"), resolve(out, "social.png"));
    },
  };
}

const words: Plugin = {
  name: "site-words",
  transformIndexHtml: { order: "pre", handler: (html) => html.replace(/%([A-Z_]+)%/g, (all, key: string) => WORDS[key] ?? all) },
};

export default defineConfig({
  root: resolve(here, "site"),
  base: "./", // works from any folder, https://<owner>.github.io/<name>/ included
  plugins: [assets(), words, react(), tailwindcss()],
  define: { __EDITION__: JSON.stringify("web"), __APP_VERSION__: JSON.stringify(version) },
  resolve: { alias: [{ find: /^(?:\.\.\/)+services\/api$/, replacement: resolve(here, "src/web/engine.ts") }] },
  server: { host: "127.0.0.1", port: 5180, strictPort: true, fs: { allow: [here] } },
  preview: { host: "127.0.0.1", port: 4180, strictPort: true },
  build: {
    outDir: resolve(here, "dist-site"), emptyOutDir: true, assetsInlineLimit: 0,
    rollupOptions: { input: { index: resolve(here, "site/index.html"), app: resolve(here, "site/app/index.html"), notfound: resolve(here, "site/404.html") } },
  },
});
