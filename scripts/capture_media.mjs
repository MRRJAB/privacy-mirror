// Regenerate docs/assets from the running application, with synthetic content only.
//   1. start Privacy Mirror     2. node scripts/capture_media.mjs [browser channel, default msedge]
// Needs FFmpeg for the GIF.
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const { chromium } = createRequire(join(root, "frontend", "package.json"))("@playwright/test");
const out = join(root, "docs", "assets");
mkdirSync(out, { recursive: true });
const app = `http://127.0.0.1:${process.env.PM_PORT ?? 8765}/#/`;
const browser = await chromium.launch({ channel: process.argv[2] ?? "msedge" });

async function open(theme, width, height) {
  const context = await browser.newContext({ viewport: { width, height } });
  await context.addInitScript((t) => localStorage.setItem("privacy-mirror.preferences", JSON.stringify({ theme: t })), theme);
  return context.newPage();
}

// Screenshots
let page = await open("dark", 1440, 860);
await page.goto(`${app}screenshot`);
await page.getByRole("button", { name: "Try a synthetic example" }).click();
await page.getByTestId("count").waitFor();
await page.waitForTimeout(600);
await page.screenshot({ path: join(out, "screenshot-findings.png") });
await page.goto(`${app}firewall`);
await page.getByRole("button", { name: "Try a synthetic example" }).click();
await page.getByRole("button", { name: "Check text" }).click();
await page.getByText("What was found").waitFor();
await page.waitForTimeout(600);
await page.screenshot({ path: join(out, "screenshot-firewall.png") });
await page.goto(`${app}analytics`);
await page.getByText("Detailed results").waitFor();
await page.getByText("Measured detection quality").scrollIntoViewIfNeeded();
await page.screenshot({ path: join(out, "screenshot-benchmark.png"), fullPage: true });
page = await open("light", 1440, 860);
await page.goto(`${app}screenshot`);
await page.getByRole("button", { name: "Try a synthetic example" }).click();
await page.getByTestId("count").waitFor();
await page.getByRole("button", { name: "Protect all" }).click();
await page.getByTestId("compare").waitFor();
await page.getByRole("button", { name: "Run verification" }).click();
await page.getByTestId("report").waitFor();
await page.waitForTimeout(400);
await page.screenshot({ path: join(out, "screenshot-protected-light.png") });

// GIF: real pictures of a real run, at the real speed (time is measured for each picture)
const folder = mkdtempSync(join(tmpdir(), "pm-media-"));
page = await open("dark", 1280, 720);
await page.goto(`${app}screenshot`);
await page.waitForTimeout(800);
const times = [];
let recording = true;
const recorder = (async () => {
  while (recording) {
    const started = Date.now();
    await page.screenshot({ path: join(folder, `${String(times.length).padStart(4, "0")}.png`) });
    times.push(started);
    await new Promise((r) => setTimeout(r, Math.max(0, 125 - (Date.now() - started))));
  }
})();
await page.waitForTimeout(700);
await page.getByRole("button", { name: "Try a synthetic example" }).click();
await page.getByTestId("count").waitFor();
await page.waitForTimeout(1800);
await page.getByRole("button", { name: "Protect all" }).click();
await page.getByTestId("compare").waitFor();
const slider = page.getByLabel("Compare the original and the protected picture");
for (const at of [30, 45, 60, 75, 90, 75, 60, 45, 30, 15, 5]) {
  await slider.fill(String(at));
  await page.waitForTimeout(130);
}
await page.getByRole("button", { name: "Run verification" }).click();
await page.getByTestId("report").waitFor();
await page.waitForTimeout(2200);
recording = false;
await recorder;
const list = times.map((t, i) => `file '${String(i).padStart(4, "0")}.png'\nduration ${(((times[i + 1] ?? t + 125) - t) / 1000).toFixed(3)}`).join("\n");
execFileSync("ffmpeg", ["-y", "-v", "error", "-protocol_whitelist", "file,pipe", "-f", "concat", "-safe", "0", "-i", "pipe:0", "-vf",
  "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", join(out, "demo.gif")],
  { input: list.replaceAll("file '", `file 'file:${folder.replaceAll("\\", "/")}/`) });
rmSync(folder, { recursive: true });

// Banners
const font = (name) => readFileSync(join(root, "demo", "fonts", name)).toString("base64");
const rows = [["DB_PASSWORD=Orchid#4821", 74], ["IBAN FR76 3000 6000 0112", 80], ["sarah.martin@example.com", 80], ["Salary: 4,250 EUR", 58], ["Deploy on Thursday", 0]];
const banner = (w, h, k) => `<style>
@font-face{font-family:G;src:url(data:font/woff2;base64,${font("geist.woff2")});font-weight:100 900}
@font-face{font-family:M;src:url(data:font/woff2;base64,${font("geist-mono.woff2")});font-weight:100 900}
*{margin:0;box-sizing:border-box}body{width:${w}px;height:${h}px;background:#0b0e13;color:#e8ecf2;font-family:G;display:grid;grid-template-columns:1.02fr 1fr;align-items:center;gap:${40 * k}px;padding:0 ${64 * k}px}
h1{font-size:${58 * k}px;letter-spacing:-.03em;line-height:1.04;margin:${20 * k}px 0 ${16 * k}px}p{font-size:${21 * k}px;line-height:1.45;color:#9aa6b8}b{font-size:${24 * k}px;font-weight:600}
.n{display:flex;align-items:center;gap:${12 * k}px}.m{display:grid;grid-template-columns:1fr 1fr;border:1px solid #28303d;border-radius:${14 * k}px;background:#12161d;font:${17 * k}px M;overflow:hidden}
.m div{padding:${20 * k}px 0 ${20 * k}px ${20 * k}px;overflow:hidden;white-space:nowrap}.m div:first-child{border-right:${3 * k}px solid #5b93ff}.m span{display:flex;align-items:center;height:${50 * k}px}.m i{display:block;height:${21 * k}px;border-radius:3px;background:#e8ecf2}</style>
<div><div class=n><svg width=${40 * k} height=${40 * k} viewBox="2 2 28 28" fill="none"><path d="M16 4v24" stroke="#5b93ff" stroke-width="2" stroke-linecap="round"/><path d="M11.5 9.500h-6M11.500 16h-8M11.500 22.500h-4.500" stroke="#2bbfd6" stroke-width="2.600" stroke-linecap="round"/><rect x="20.500" y="7.700" width="7.300" height="3.600" rx="1" fill="#e8ecf2"/><rect x="20.500" y="14.200" width="9.300" height="3.600" rx="1" fill="#e8ecf2"/><rect x="20.500" y="20.700" width="5.800" height="3.600" rx="1" fill="#e8ecf2"/></svg><b>Privacy Mirror</b></div>
<h1>Think before you share.</h1><p>Finds and masks what a screenshot, a recording or a prompt gives away. On your own computer.</p></div>
<div class=m><div>${rows.map(([t]) => `<span>${t}</span>`).join("")}</div><div>${rows.map(([t, n]) => `<span>${n ? `<i style="width:${n}%"></i>` : t}</span>`).join("")}</div></div>`;
for (const [name, w, h, k] of [["banner-github", 1280, 640, 1], ["banner-linkedin", 1200, 627, 0.95]]) {
  const p = await (await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: name === "banner-github" ? 1 : 2 })).newPage();
  await p.setContent(banner(w, h, k));
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: join(out, `${name}.png`) });
}
await browser.close();
console.log(`written to ${out}`);
