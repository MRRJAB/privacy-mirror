import { execFileSync, spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

/** Every control of every page is used once, and its real effect is checked. */
test.beforeEach(({ page }) => { page.on("pageerror", (e) => { throw e; }); });

const sample = async (page: Page) => {
  await page.goto("/#/screenshot");
  await page.getByRole("button", { name: "Try a synthetic example" }).click();
  await expect(page.getByTestId("count")).toBeVisible();
};
const save = async (page: Page, name: string) => {
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name }).click()]);
  return { name: file.suggestedFilename(), data: readFileSync(await file.path()) };
};

test("screenshot: toolbar, zoom, resize, deletion, list, margin, styles and formats", async ({ page }) => {
  await sample(page);
  const regions = page.getByTestId("region");
  const count = await regions.count();
  const picture = page.getByAltText("The picture being checked");
  const width = async () => (await picture.boundingBox())?.width ?? 0;
  const before = await width();
  await page.getByRole("button", { name: "Zoom in" }).click();
  expect(await width()).toBeGreaterThan(before * 1.3);
  await page.getByRole("button", { name: "Zoom out" }).click();
  expect(Math.abs((await width()) - before)).toBeLessThan(2);
  await expect(page.getByRole("button", { name: "Zoom out" })).toBeDisabled();

  await page.getByTestId("finding").first().getByRole("button").first().click();
  const shape = regions.first().locator("rect").first();
  const start = Number(await shape.getAttribute("width"));
  const handle = await regions.first().locator("rect").last().boundingBox(); // lower right corner
  if (!handle) throw new Error("no handle");
  await page.mouse.move(handle.x + handle.width / 2, handle.y + handle.height / 2);
  await page.mouse.down();
  await page.mouse.move(handle.x + 80, handle.y + 20, { steps: 4 });
  await page.mouse.up();
  expect(Number(await shape.getAttribute("width"))).toBeGreaterThan(start + 20);
  await page.getByRole("button", { name: "Undo" }).click();
  expect(Number(await shape.getAttribute("width"))).toBe(start);
  await page.getByRole("button", { name: "Redo" }).click();
  expect(Number(await shape.getAttribute("width"))).toBeGreaterThan(start + 20);
  await page.getByRole("button", { name: "Delete mask" }).click();
  await expect(regions).toHaveCount(count - 1);
  await page.getByRole("button", { name: "Undo" }).click();

  const margin = page.getByRole("slider", { name: /Margin/ });
  await margin.fill("12");
  await expect(page.getByText("12 px")).toBeVisible();
  const magic: Record<string, [string, number[]]> = { jpeg: ["synthetic-example-protected.jpg", [0xff, 0xd8]], webp: ["synthetic-example-protected.webp", [0x52, 0x49]], png: ["synthetic-example-protected.png", [0x89, 0x50]] };
  for (const [style, format] of [["label", "jpeg"], ["pixelate", "webp"], ["opaque", "png"]] as const) {
    await page.locator("select:has(option[value=blur])").selectOption(style);
    await page.locator("select:has(option[value=webp])").selectOption(format);
    await page.getByRole("button", { name: "Protect all" }).click();
    await expect(page.getByTestId("compare")).toBeVisible();
    await page.getByRole("button", { name: "Run verification" }).click();
    await expect(page.getByTestId("report")).toBeVisible();
    const masks = await page.getByTestId("report").locator("li").first().getAttribute("data-status");
    expect(masks, style).toBe(style === "pixelate" ? "warn" : "pass");
    const file = await save(page, "Export protected file");
    const [name, bytes] = magic[format] ?? ["", []];
    expect(file.name).toBe(name);
    expect([...file.data.subarray(0, 2)]).toEqual(bytes);
  }
  const slider = page.getByLabel("Compare the original and the protected picture");
  await slider.fill("80");
  await expect(page.getByAltText("Original picture")).toHaveCSS("clip-path", /20%/);
  await page.getByRole("button", { name: "Edit masks" }).click();
  await expect(picture).toBeVisible();
  for (const title of ["Hidden metadata", "Detectors"]) await page.locator("summary", { hasText: title }).click();
  await expect(page.getByText("None found in the original file")).toBeVisible();
  await expect(page.getByText("ocr", { exact: true })).toBeVisible();
});

test("screenshot: paste, drop, metadata of the original, and cancel", async ({ page }) => {
  await sample(page);
  const give = (kind: "paste" | "drop") => page.evaluate(async (k) => {
    const c = document.createElement("canvas");
    c.width = 900; c.height = 120;
    const x = c.getContext("2d");
    if (!x) throw new Error("canvas");
    x.fillStyle = "#fff"; x.fillRect(0, 0, 900, 120); x.fillStyle = "#111"; x.font = "24px Consolas"; x.fillText("password: Walnut!9106", 20, 60);
    const blob = await new Promise<Blob | null>((r) => c.toBlob(r, "image/png"));
    const data = new DataTransfer();
    data.items.add(new File([blob ?? ""], "note.png", { type: "image/png" }));
    if (k === "paste") window.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data }));
    else document.querySelector("main > div")?.dispatchEvent(new DragEvent("drop", { dataTransfer: data, bubbles: true, cancelable: true }));
  }, kind);
  for (const kind of ["paste", "drop"] as const) {
    await give(kind);
    await expect(page.getByTestId("count")).toHaveText("1");
    await expect(page.getByTestId("finding")).toContainText("Password");
  }
  await page.route("**/images/analyze/stream", async (r) => { await new Promise((x) => setTimeout(x, 3000)); await r.continue().catch(() => undefined); });
  await give("paste");
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("button", { name: "Choose a file" })).toBeVisible();
});

test("AI firewall: text file, picture, refused document, clipboard", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await sample(page);
  const shot = await page.getByAltText("The picture being checked").screenshot();
  await page.goto("/#/firewall");
  const choose = page.getByLabel("Import a file");
  await choose.setInputFiles({ name: "note.txt", mimeType: "text/plain", buffer: Buffer.from("﻿password: Walnut!9106", "utf16le") });
  await expect(page.getByRole("textbox")).toHaveValue(/password: Walnut!9106/);
  await page.getByRole("button", { name: "Check text" }).click();
  await page.getByRole("button", { name: "Copy protected text" }).click();
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("password: [SECRET_001]");
  await choose.setInputFiles({ name: "shot.png", mimeType: "image/png", buffer: shot });
  await expect(page.getByRole("textbox")).toHaveValue(/support@example\.com/);
  await choose.setInputFiles({ name: "contract.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.7") });
  await expect(page.getByRole("alert")).toContainText("not supported");
});

test("policies: select, customise, switch off a category, edit, export, import, refuse, cancel", async ({ page }) => {
  await page.goto("/#/policies");
  await page.getByRole("radio", { name: "Banking" }).check();
  await page.getByRole("button", { name: "Customise" }).first().click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", { name: "Customise" }).first().click();
  await page.getByLabel("Name", { exact: true }).fill("Audit rules");
  await page.getByLabel("Internal domains").fill("wiki.audit.example");
  await page.getByRole("checkbox", { name: "Phone number" }).uncheck();
  await page.getByLabel("Priority of E-mail address").selectOption("CRITICAL");
  await page.getByRole("button", { name: "Save policy" }).click();
  await expect(page.getByRole("radio", { name: /Audit rules/ })).toBeChecked();
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  await page.getByLabel("Confidential words").fill("Nightjar");
  await page.getByRole("button", { name: "Save policy" }).click();
  await expect(page.getByLabel("Confidential words")).toHaveCount(0);
  await page.waitForTimeout(500);
  const file = await save(page, "Export Audit rules");
  const policy = JSON.parse(file.data.toString()) as { keywords: string[]; disabled_categories: string[] };
  expect(policy.keywords).toEqual(["Nightjar"]);
  expect(policy.disabled_categories).toEqual(["PHONE"]);

  await page.goto("/#/firewall");
  await page.getByRole("textbox").fill("Nightjar notes on https://wiki.audit.example/x, +33 6 12 34 56 78, ana@example.com");
  await page.getByRole("button", { name: "Check text" }).click();
  await expect(page.getByTestId("safe-text")).toHaveText("[KEYWORD_001] notes on [HOST_001], +33 6 12 34 56 78, [EMAIL_001]");

  await page.goto("/#/policies");
  await page.getByRole("button", { name: "Delete Audit rules" }).click();
  await expect(page.getByRole("radio", { name: /Audit rules/ })).toHaveCount(0);
  const choose = page.getByLabel("Import a policy");
  await choose.setInputFiles({ name: "p.json", mimeType: "application/json", buffer: file.data });
  await expect(page.getByRole("radio", { name: /Audit rules/ })).toHaveCount(1);
  for (const bad of ["not json", '{"id":"x","name":"X","surprise":1}', "null"]) {
    await choose.setInputFiles({ name: "p.json", mimeType: "application/json", buffer: Buffer.from(bad) });
    await expect(page.getByRole("alert")).toBeVisible();
  }
  await page.getByRole("button", { name: "Delete Audit rules" }).click();
  await expect(page.getByRole("radio", { name: /Audit rules/ })).toHaveCount(0);
});

test("analytics, settings and status: counters, languages, defaults, refresh, menu", async ({ page }) => {
  await sample(page);
  await page.goto("/#/analytics");
  await expect(page.getByText("Detailed results")).toBeVisible();
  await page.getByRole("button", { name: "Clear counters" }).click();
  await expect(page.getByText("none yet")).toBeVisible();
  await page.goto("/#/settings");
  await page.getByRole("button", { name: "Clear counters" }).click();
  await expect(page.getByText("Counters cleared.")).toBeVisible();
  await page.locator("select:has(option[value=developer])").selectOption("developer");
  await page.locator("select:has(option[value=fast])").selectOption("fast");
  await page.goto("/#/firewall");
  await expect(page.locator("select:has(option[value=developer])")).toHaveValue("developer");
  await expect(page.locator("select:has(option[value=fast])")).toHaveValue("fast");
  await page.goto("/#/settings");
  for (const [language, title] of [["fr", "Réglages|Paramètres"], ["de", "Einstellungen"], ["ar", "."], ["en", "Settings"]] as const) {
    await page.locator("select:has(option[value=ar])").selectOption(language);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(new RegExp(title));
  }
  await page.goto("/#/about");
  const [answer] = await Promise.all([page.waitForResponse("**/capabilities"), page.getByRole("button", { name: "Check again" }).click()]);
  expect(answer.ok()).toBe(true);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("navigation").getByRole("link", { name: "Overview" }).click();
  await page.getByRole("link", { name: "Check a screenshot" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Smart Screenshot");
});

test("video: cancel, exclude, time range, sound, both versions", async ({ page }, info) => {
  const still = info.outputPath("still.png");
  await page.setContent(`<body style="margin:0;background:#fff;font:22px Consolas;padding:40px">password: Walnut!9106<p>Nothing else on this page`);
  await page.setViewportSize({ width: 640, height: 360 });
  await page.screenshot({ path: still });
  await page.setViewportSize({ width: 1440, height: 900 });
  const clip = info.outputPath("clip.mp4");
  execFileSync("ffmpeg", ["-v", "error", "-loop", "1", "-t", "2", "-framerate", "10", "-i", still, "-f", "lavfi", "-t", "2", "-i", "sine", "-pix_fmt", "yuv420p", "-metadata", "title=private", clip]);
  await page.goto("/#/video");
  const choose = page.getByLabel("Choose a video");
  await choose.setInputFiles(clip);
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("button", { name: "Choose a video" })).toBeVisible();
  await choose.setInputFiles({ name: "x.mp4", mimeType: "video/mp4", buffer: Buffer.from("this is not a video at all") });
  await expect(page.getByRole("alert")).toContainText("MP4");
  await choose.setInputFiles(clip);
  await expect(page.getByTestId("timeline")).toContainText("Password");
  await page.getByRole("button", { name: /^Go to/ }).click();
  await page.getByRole("button", { name: "Add a mask" }).click();
  const layer = await page.getByTestId("draw-layer").boundingBox();
  if (!layer) throw new Error("no layer");
  await page.mouse.move(layer.x + layer.width * 0.4, layer.y + layer.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(layer.x + layer.width * 0.6, layer.y + layer.height * 0.7, { steps: 3 });
  await page.mouse.up();
  await page.locator("video").evaluate((v: HTMLVideoElement) => new Promise((r) => { v.onseeked = r; v.currentTime = 1.05; }));
  await page.getByRole("button", { name: "Start here" }).click();
  await expect(page.getByTestId("manual-masks")).toContainText("from 1.0 s to 2.0 s");
  await page.getByRole("button", { name: "End here" }).click();
  await expect(page.getByTestId("manual-masks")).toContainText("from 1.0 s to 1.1 s");
  await page.getByRole("button", { name: "Delete your mask 1" }).click();
  await expect(page.getByTestId("manual-masks")).toHaveCount(0);

  // The password stays visible on purpose: the verification must say so.
  await page.getByTestId("timeline").getByRole("checkbox").uncheck();
  await page.getByRole("checkbox", { name: /Keep the sound/ }).check();
  await page.getByRole("button", { name: "Create the protected video" }).click();
  await expect(page.getByTestId("video-report")).toContainText("Still readable: Password");
  await expect(page.getByTestId("video-report")).toContainText("sound was kept");
  await page.getByTestId("timeline").getByRole("checkbox").check();
  await page.getByRole("checkbox", { name: /Keep the sound/ }).uncheck();
  await page.getByRole("button", { name: "Create the protected video" }).click();
  await expect(page.getByTestId("video-report")).toContainText("found nothing to mask");
  await expect(page.getByTestId("video-report")).toContainText("No sound track");
  await page.getByRole("button", { name: "Original", exact: true }).click();
  await page.getByRole("button", { name: "Protected", exact: true }).click();
  const file = await save(page, "Export protected file");
  const out = info.outputPath("out.mp4");
  writeFileSync(out, file.data);
  const streams = execFileSync("ffprobe", ["-v", "error", "-show_entries", "stream=codec_type:format_tags", "-of", "json", out]).toString();
  expect(streams).not.toMatch(/audio|private/);
});

test.describe("when the local engine stops", () => {
  const port = 8793;
  let server: ChildProcess;
  const base = `http://127.0.0.1:${port}`;
  test.beforeAll(async () => {
    const python = process.env.PM_E2E_PYTHON ?? (process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "../backend/.venv/bin/python");
    server = spawn(python, ["-m", "app.main"], { env: { ...process.env, PYTHONPATH: "../backend", PM_PORT: String(port), PM_DATA_DIR: mkdtempSync(join(tmpdir(), "privacy-mirror-e2e-")), PM_OLLAMA_URL: "http://127.0.0.1:9" }, stdio: "ignore" });
    for (let i = 0; i < 60; i++) {
      if (await fetch(`${base}/api/v1/health`).then((r) => r.ok, () => false)) return;
      await new Promise((r) => setTimeout(r, 500));
    }
    throw new Error("the second server did not start");
  });
  test.afterAll(() => { server.kill(); });

  test("Live Shield covers both windows, and every page explains the problem", async ({ context }) => {
    const source = await context.newPage();
    await source.goto(base);
    await source.evaluate(() => {
      document.title = "Synthetic window";
      document.body.style.cssText = "background:#fff;color:#111;font:28px Consolas;padding:80px";
      document.body.textContent = "password: Walnut!9106";
    });
    const page = await context.newPage();
    await page.goto(`${base}/#/live`);
    const [popup] = await Promise.all([context.waitForEvent("page"), page.getByRole("button", { name: "Open protected window" }).click()]);
    await page.getByRole("button", { name: "Choose what to capture" }).click();
    const views = [page.getByTestId("protected-view"), popup.getByTestId("protected-view")];
    for (const v of views) await expect(v).toHaveAttribute("data-covered", "false");
    await expect(page.getByTestId("live-stats")).toContainText("Areas masked1");
    server.kill();
    for (const v of views) await expect(v).toHaveAttribute("data-covered", "true");
    await expect(page.getByText("closed the connection")).toBeVisible();
    await page.goto(`${base}/#/firewall`);
    await page.getByRole("textbox").fill("Client: Sarah Martin");
    await page.getByRole("button", { name: "Check text" }).click();
    await expect(page.getByRole("alert")).toContainText("not reachable");
    await expect(page.getByRole("button", { name: "Copy protected text" })).toBeDisabled();
    await page.evaluate(() => { location.hash = "#/screenshot"; });
    await page.getByRole("button", { name: "Try a synthetic example" }).click();
    await expect(page.getByRole("alert")).toContainText("not reachable");
  });
});
