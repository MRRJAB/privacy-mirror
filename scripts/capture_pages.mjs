// Real screenshots of every page in docs/screenshots, taken from the running application with synthetic content only.
//   1. start Privacy Mirror     2. node scripts/capture_pages.mjs [browser channel, default msedge]
// Needs FFmpeg. Every result shown was computed during the capture: nothing is drawn or edited afterwards.
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const { chromium } = createRequire(join(root, "frontend", "package.json"))("@playwright/test");
const out = join(root, "docs", "screenshots");
mkdirSync(out, { recursive: true });
const app = `http://127.0.0.1:${process.env.PM_PORT ?? 8765}/`;
const folder = mkdtempSync(join(tmpdir(), "pm-media-"));
const browser = await chromium.launch({ channel: process.argv[2] ?? "msedge", args: ["--auto-select-tab-capture-source-by-title=Synthetic window"] });
const errors = [];

async function context(preferences = {}, viewport = { width: 1440, height: 900 }) {
  const c = await browser.newContext({ viewport, reducedMotion: "reduce" });
  await c.addInitScript((p) => location.protocol === "http:" && localStorage.setItem("privacy-mirror.preferences", JSON.stringify(p)), { theme: "dark", ...preferences });
  c.on("page", (p) => p.on("pageerror", (e) => errors.push(String(e))));
  return c;
}
const save = async (page, name, fullPage = false) => {
  const size = page.viewportSize();
  if (fullPage) { // a taller window instead of a stitched picture: the side bar keeps its full height
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.setViewportSize({ width: size.width, height: Math.max(size.height, height) });
  }
  await page.waitForTimeout(800);
  await page.screenshot({ path: join(out, `${name}.png`) });
  if (fullPage) await page.setViewportSize(size);
  console.log(name);
};
const sample = async (page) => {
  await page.goto(`${app}#/screenshot`);
  await page.getByRole("button", { name: "Try a synthetic example" }).click();
  await page.getByTestId("count").waitFor();
};
const protect = async (page) => {
  await page.getByRole("button", { name: "Protect all" }).click();
  await page.getByTestId("compare").waitFor();
  await page.getByRole("button", { name: "Run verification" }).click();
  await page.getByTestId("report").waitFor();
};

const dark = await context();
const page = await dark.newPage();
await page.goto(app);
await page.getByRole("heading", { level: 1 }).waitFor();
await page.waitForTimeout(2500); // the status of the local model takes two seconds
await save(page, "01-overview");
await page.goto(`${app}#/screenshot`);
await save(page, "02-screenshot-start");
await sample(page);
await save(page, "02-screenshot-findings");
await protect(page);
await save(page, "02-screenshot-protected-and-verified");

await page.goto(`${app}#/firewall`);
await page.getByRole("button", { name: "Try a synthetic example" }).click();
await page.getByRole("button", { name: "Check text" }).click();
await page.getByText("What was found").waitFor();
await save(page, "05-ai-firewall", true);

// Video: a synthetic page recorded while it scrolls
const still = join(folder, "still.png");
const clip = join(folder, "synthetic-recording.mp4");
const draw = await dark.newPage();
await draw.setViewportSize({ width: 1280, height: 1000 });
await draw.setContent(`<body style="margin:0;background:#fff;color:#1f2328;font:24px 'Segoe UI';padding:150px 60px"><h2>Deployment notes</h2>
<p>Client: Sarah Martin<p>E-mail: sarah.martin@example.com<p style="font-family:Consolas">DB_PASSWORD=Orchid#4821<p>The release starts on Thursday at 14:00.`);
await draw.screenshot({ path: still });
await draw.close();
execFileSync("ffmpeg", ["-v", "error", "-loop", "1", "-framerate", "10", "-t", "4", "-i", still, "-vf", "crop=1280:720:0:'min(t*60,200)'", "-pix_fmt", "yuv420p", clip]);
await page.goto(`${app}#/video`);
await save(page, "03-video-start");
await page.getByLabel("Choose a video").setInputFiles(clip);
await page.getByTestId("timeline").waitFor({ timeout: 180_000 });
await page.getByRole("button", { name: "Create the protected video" }).click();
await page.getByTestId("video-report").waitFor({ timeout: 180_000 });
await page.locator("video").evaluate((v) => new Promise((r) => { v.onseeked = r; v.currentTime = 1; }));
await save(page, "03-video-protected-and-verified", true);

// Live Shield: a real capture of another tab
const source = await dark.newPage();
await source.goto(app);
await source.evaluate(() => {
  document.title = "Synthetic window";
  document.body.style.cssText = "background:#fff;color:#111;font:30px Consolas;padding:80px";
  document.body.innerText = "Release checklist\n\nClient: Sarah Martin\npassword: Orchid#4821\n\nDeploy on Thursday";
});
await page.goto(`${app}#/live`);
await save(page, "04-live-start");
const [popup] = await Promise.all([dark.waitForEvent("page"), page.getByRole("button", { name: "Open protected window" }).click()]);
await page.getByRole("button", { name: "Choose what to capture" }).click();
await page.locator('[data-testid="protected-view"][data-covered="false"]').waitFor({ timeout: 60_000 });
await popup.locator('[data-testid="protected-view"][data-covered="false"]').waitFor({ timeout: 60_000 });
await page.waitForTimeout(2500);
await save(page, "04-live-running", true);
await save(popup, "04-live-protected-window");
await page.goto(`${app}#/policies`);
await save(page, "06-privacy-policies", true);
await page.goto(`${app}#/analytics`);
await page.getByText("Detailed results").waitFor();
await page.waitForTimeout(1200);
await save(page, "07-analytics", true);
await page.goto(`${app}#/settings`);
await save(page, "08-settings", true);
await page.goto(`${app}#/about`);
await page.waitForTimeout(2500);
await save(page, "09-about-and-status", true);

const light = await (await context({ theme: "light" })).newPage();
await sample(light);
await protect(light);
await save(light, "10-light-theme");
const phone = await (await context({}, { width: 390, height: 844 })).newPage();
await sample(phone);
await save(phone, "11-phone-width", true);
const arabic = await (await context({ language: "ar" })).newPage();
await arabic.goto(app);
await arabic.waitForTimeout(2500);
await save(arabic, "12-arabic-right-to-left");

await browser.close();
rmSync(folder, { recursive: true });
console.log(`written to ${out}; page errors: ${errors.length}`);
if (errors.length) { console.error(errors); process.exit(1); }
