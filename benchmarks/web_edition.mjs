// Runs the engine of the browser edition on a list of pictures, in a real browser. Called by web_edition.py.
// node web_edition.mjs <jobs.json> <output.json> <channel> [tuning as JSON]
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const [jobsFile, outputFile, channel, tuning = "{}"] = process.argv.slice(2);
const frontend = fileURLToPath(new URL("../frontend/", import.meta.url));
const require = createRequire(`${frontend}package.json`);
const { chromium } = require("@playwright/test");
const { createServer } = await import(new URL("../frontend/node_modules/vite/dist/node/index.js", import.meta.url).href);

const server = await createServer({ configFile: `${frontend}vite.site.config.ts`, logLevel: "error" });
await server.listen();
const browser = await chromium.launch(channel ? { channel } : {});
const page = await browser.newPage();
await page.goto("http://127.0.0.1:5180/app/");
await page.waitForTimeout(4000); // the first start of the development server reloads the page once
const src = `/@fs/${frontend.replaceAll("\\", "/")}src/web`;
await page.evaluate(async ([base, changes]) => {
  const ocr = await import(/* @vite-ignore */ `${base}/ocr.ts`);
  Object.assign(ocr.TUNING, changes);
  window.engine = (await import(/* @vite-ignore */ `${base}/engine.ts`)).api;
}, [src, JSON.parse(tuning)]);

const results = [];
for (const job of JSON.parse(readFileSync(jobsFile, "utf8"))) {
  const data = readFileSync(job.file).toString("base64");
  results.push(await page.evaluate(async ([id, base64, withText]) => {
    const file = new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))]);
    let result = null;
    const t0 = performance.now();
    await window.engine.analyzeImage(file, "default", "intelligent", {}, (e) => { if (e.type === "result") result = e.result; }, new AbortController().signal);
    const elapsed = performance.now() - t0;
    const regions = result.detections.map((d) => ({ bounding_box: d.bounding_box, category: d.category }));
    const blob = await window.engine.redactImage(file, { regions, style: "opaque", padding: 3, format: "png" });
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let text = "";
    for (let i = 0; i < bytes.length; i += 30000) text += String.fromCharCode(...bytes.subarray(i, i + 30000));
    const read = withText ? (await window.engine.extractText(file)).text : "";
    return { id, elapsed, detections: result.detections, limits: result.limits, text: read, exported: btoa(text) };
  }, [job.id, data, job.text ?? false]));
}
writeFileSync(outputFile, JSON.stringify({ browser: browser.version(), results }));
await browser.close();
await server.close();
