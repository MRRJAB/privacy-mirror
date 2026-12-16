import { execFileSync } from "node:child_process";
import { copyFileSync, readFileSync, writeFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

/** Any request that leaves the local machine, and any page error, fails the test. */
test.beforeEach(({ page }) => {
  page.on("request", (r) => {
    const { hostname, protocol } = new URL(r.url());
    if (!["blob:", "data:"].includes(protocol)) expect(hostname).toBe("127.0.0.1");
  });
  page.on("pageerror", (e) => { throw e; });
});

const analyseSample = async (page: Page) => {
  await page.goto("/#/screenshot");
  await page.getByRole("button", { name: "Try a synthetic example" }).click();
  await expect(page.getByTestId("count")).toBeVisible();
};
const exportFile = async (page: Page) => {
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export protected file" }).click()]);
  return { name: file.suggestedFilename(), path: await file.path() };
};

test("starts, and every page opens", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Think before you share.");
  for (const name of ["Smart Screenshot", "Video Protection", "Live Shield", "AI Firewall", "Privacy Policies", "Analytics", "Settings", "About and status"]) {
    await page.getByRole("navigation").getByRole("link", { name }).click();
    await expect(page.getByRole("heading", { level: 1 })).toContainText(name);
  }
  await expect(page.getByText("RapidOCR")).toBeVisible();
});

test("analyses, protects, verifies and exports; the exported file is clean when it is imported again", async ({ page }, info) => {
  await analyseSample(page);
  const labels = await page.getByTestId("finding").allInnerTexts();
  for (const expected of ["Connection string", "API key", "Access token", "IBAN", "E-mail address", "Phone number", "Person name"])
    expect(labels.some((l) => l.includes(expected)), expected).toBe(true);
  expect(Number(await page.getByTestId("score").getAttribute("data-score"))).toBeGreaterThan(70);

  await page.getByRole("button", { name: "Protect all" }).click();
  await expect(page.getByTestId("compare")).toBeVisible();
  await expect(page.getByTestId("score")).toHaveAttribute("data-score", "0");
  await page.getByRole("button", { name: "Run verification" }).click();
  await expect(page.getByTestId("report").locator("li")).toHaveCount(5);
  await expect(page.getByTestId("report").locator("li:not([data-status=pass])")).toHaveCount(0);

  const file = await exportFile(page);
  expect(file.name).toBe("synthetic-example-protected.png");
  const copy = info.outputPath("again.png");
  copyFileSync(file.path, copy);
  await page.getByRole("button", { name: "Start over" }).click();
  await page.getByLabel("Choose a file").setInputFiles(copy);
  await expect(page.getByTestId("count")).toHaveText("0");
});

test("edits masks: draw, delete with the keyboard, undo, and a stale file cannot be exported", async ({ page }) => {
  await analyseSample(page);
  const regions = page.getByTestId("region");
  const before = await regions.count();
  await page.getByRole("button", { name: "Add a mask" }).click();
  const box = await page.getByAltText("The picture being checked").boundingBox();
  if (!box) throw new Error("no picture");
  await page.mouse.move(box.x + box.width * 0.7, box.y + box.height * 0.6);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.9, box.y + box.height * 0.75, { steps: 4 });
  await page.mouse.up();
  await expect(regions).toHaveCount(before + 1);
  await page.keyboard.press("Control+z");
  await expect(regions).toHaveCount(before);
  await regions.first().focus();
  await page.keyboard.press("Delete");
  await expect(regions).toHaveCount(before - 1);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(regions).toHaveCount(before);

  // Keep one critical value visible: the score must say so.
  await page.getByRole("button", { name: "Keep this visible" }).first().click();
  await page.getByRole("button", { name: /Apply masks/ }).click();
  await expect(page.getByTestId("score")).not.toHaveAttribute("data-score", "0");
  await page.getByRole("button", { name: "Mask this" }).click();
  await expect(page.getByText("The protected file is out of date")).toBeVisible();
  await expect(page.getByRole("button", { name: "Export protected file" })).toHaveCount(0);
});

test("refuses a file that is not a picture", async ({ page }) => {
  await page.goto("/#/screenshot");
  await page.getByLabel("Choose a file").setInputFiles({ name: "fake.png", mimeType: "image/png", buffer: Buffer.from("<html>not a picture</html>") });
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose a file" })).toBeVisible();
});

test("a custom policy with a confidential word changes the result", async ({ page }) => {
  await page.goto("/#/policies");
  await page.getByRole("button", { name: "Customise" }).first().click();
  await page.getByLabel("Name", { exact: true }).fill("Launch team");
  await page.getByLabel("Confidential words").fill("Bluebird");
  await page.getByRole("button", { name: "Save policy" }).click();
  await expect(page.getByRole("radio", { name: /Launch team/ })).toBeChecked();
  await page.goto("/#/firewall");
  await page.getByRole("textbox").fill("The Bluebird demo is on Monday.");
  await page.getByRole("button", { name: "Check text" }).click();
  await expect(page.getByTestId("safe-text")).not.toContainText("Bluebird");
  await page.goto("/#/policies");
  await page.getByRole("button", { name: "Delete Launch team" }).click();
  await expect(page.getByRole("radio", { name: /Launch team/ })).toHaveCount(0);
});

test("AI firewall: repeated values share a placeholder, a value can be kept, the text can be exported", async ({ page }) => {
  await page.goto("/#/firewall");
  await page.getByRole("button", { name: "Try a synthetic example" }).click();
  await page.getByRole("button", { name: "Check text" }).click();
  const safe = page.getByTestId("safe-text");
  await expect(safe).toContainText("[SECRET_001]");
  const text = await safe.innerText();
  expect(text).not.toContain("sk_live_");
  expect(text).not.toContain("Sarah Martin");
  expect(text.split("[PERSON_001]")).toHaveLength(3);
  await page.getByRole("button", { name: "+33 6 12 34 56 78" }).click();
  await expect(safe).toContainText("+33 6 12 34 56 78");
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download" }).click()]);
  expect(readFileSync(await file.path(), "utf8")).not.toContain("sk_live_");
});

test("works without Ollama: the advanced mode is offered as unavailable", async ({ page }) => {
  await page.goto("/#/about");
  await expect(page.getByRole("listitem").filter({ hasText: "Local language model" }).getByLabel("not available")).toBeVisible();
  await page.goto("/#/screenshot");
  await expect(page.locator("option[value=advanced]")).toHaveAttribute("disabled", "");
});

test("switches theme, and Arabic sets the reading direction", async ({ page }) => {
  await page.goto("/#/settings");
  await page.getByRole("button", { name: "Light" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByLabel("Language").selectOption("ar");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
});

test("protects a video and verifies the exported frames", async ({ page }, info) => {
  await analyseSample(page);
  const still = info.outputPath("still.png");
  // The content security policy forbids fetching blobs, so the picture is read back through a canvas.
  const data = await page.getByAltText("The picture being checked").evaluate((img: HTMLImageElement) => {
    const c = document.createElement("canvas");
    c.width = img.naturalWidth;
    c.height = img.naturalHeight;
    c.getContext("2d")?.drawImage(img, 0, 0);
    return c.toDataURL("image/png");
  });
  writeFileSync(still, Buffer.from(data.split(",")[1] ?? "", "base64"));
  const clip = info.outputPath("clip.mp4");
  execFileSync("ffmpeg", ["-v", "error", "-loop", "1", "-t", "2", "-framerate", "10", "-i", still, "-pix_fmt", "yuv420p", "-crf", "14", clip]);
  await page.goto("/#/video");
  await page.getByLabel("Choose a video").setInputFiles(clip);
  await expect(page.getByTestId("timeline")).toContainText("API key");
  await page.getByRole("button", { name: "Add a mask" }).click();
  const layer = await page.getByTestId("draw-layer").boundingBox();
  if (!layer) throw new Error("no draw layer");
  await page.mouse.move(layer.x + layer.width * 0.65, layer.y + layer.height * 0.1);
  await page.mouse.down();
  await page.mouse.move(layer.x + layer.width * 0.8, layer.y + layer.height * 0.2, { steps: 4 });
  await page.mouse.up();
  await expect(page.getByTestId("manual-masks").locator("li")).toHaveCount(1);
  await page.getByRole("button", { name: "Create the protected video" }).click();
  await expect(page.getByTestId("video-report").locator("li")).toHaveCount(4);
  await expect(page.getByTestId("video-report").getByLabel("warning")).toHaveCount(0);
  const file = await exportFile(page);
  expect(file.name).toBe("protected.mp4");
  expect(readFileSync(file.path).subarray(4, 8).toString()).toBe("ftyp");
  // The drawn mask is really in the file: its centre has the colour of the mask.
  const x = Math.round(1280 * 0.725), y = Math.round(720 * 0.15);
  const pixel = execFileSync("ffmpeg", ["-v", "error", "-i", file.path, "-frames:v", "1", "-vf", `format=rgb24,crop=1:1:${x}:${y}`, "-f", "rawvideo", "-"]);
  [96, 110, 132].forEach((v, i) => expect(Math.abs((pixel[i] ?? 0) - v)).toBeLessThan(12));
});

test("Live Shield shows a rewritten copy of a real tab capture, and covers it when stopped", async ({ page, context }) => {
  const source = await context.newPage();
  await source.goto("/favicon.svg");
  await source.goto("/");
  await source.evaluate(() => {
    const key = ["gh", "p_", "Zk31LmQz71TnVbXw93RsYpEuHc45JfGi6WqA"].join("");
    document.title = "Synthetic window";
    document.body.style.cssText = "background:#fff;color:#111;font:28px Consolas,monospace;padding:80px";
    document.body.textContent = `GITHUB_TOKEN=${key}`;
  });
  await page.goto("/#/live");
  const view = page.getByTestId("protected-view");
  await expect(view).toHaveAttribute("data-covered", "true");
  const [popup] = await Promise.all([context.waitForEvent("page"), page.getByRole("button", { name: "Open protected window" }).click()]);
  await page.getByRole("button", { name: "Choose what to capture" }).click();
  await expect(view).toHaveAttribute("data-covered", "false");
  await expect(popup.getByTestId("protected-view")).toHaveAttribute("data-covered", "false");
  await expect(page.getByTestId("live-stats")).toContainText("Areas masked1");
  await page.getByRole("button", { name: "Stop now" }).click();
  await expect(view).toHaveAttribute("data-covered", "true");
  await expect(popup.getByTestId("protected-view")).toHaveAttribute("data-covered", "true");
});

test("fits a phone screen without horizontal scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ["overview", "screenshot", "video", "live", "firewall", "policies", "analytics", "settings", "about"]) {
    await page.goto(`/#/${route}`);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), route).toBeLessThanOrEqual(0);
  }
});

/* Defects found by the final audit (FINAL_AUDIT.md) */

test("a mask moved away from a secret, or a blur, never brings the score to zero", async ({ page }) => {
  await analyseSample(page);
  const first = page.getByTestId("region").first();
  await first.focus();
  for (let i = 0; i < 20; i++) await page.keyboard.press("Shift+ArrowDown");
  await page.getByRole("button", { name: "Protect all" }).click();
  await expect(page.getByTestId("compare")).toBeVisible();
  expect(Number(await page.getByTestId("score").getAttribute("data-score"))).toBeGreaterThan(50);
  await analyseSampleAgain(page);
  await page.locator("select:has(option[value=blur])").selectOption("blur");
  await page.getByRole("button", { name: "Protect all" }).click();
  await expect(page.getByTestId("compare")).toBeVisible();
  expect(Number(await page.getByTestId("score").getAttribute("data-score"))).toBeGreaterThan(50);
});
const analyseSampleAgain = async (page: Page) => {
  await page.getByRole("button", { name: "Start over" }).click();
  await page.getByRole("button", { name: "Try a synthetic example" }).click();
  await expect(page.getByTestId("count")).toBeVisible();
};

test("an answer that arrives late is never attached to the next picture", async ({ page }) => {
  await analyseSample(page);
  await page.route("**/images/redact", async (r) => { await new Promise((x) => setTimeout(x, 4000)); await r.continue().catch(() => undefined); });
  await page.getByRole("button", { name: "Protect all" }).click();
  await analyseSampleAgain(page);
  await page.waitForTimeout(4500);
  await expect(page.getByRole("button", { name: "Compare" })).toBeDisabled();
});

test("a new policy says that the findings are out of date, and analyses again on request", async ({ page }) => {
  await analyseSample(page);
  await page.getByLabel("Policy").selectOption("banking");
  await expect(page.getByText("come from the previous settings")).toBeVisible();
  await page.getByRole("button", { name: "Analyse again" }).click();
  await expect(page.getByTestId("count")).toBeVisible();
  await expect(page.getByText("come from the previous settings")).toHaveCount(0);
});

test("AI firewall: the text offered for copy always matches the last choice and the current input", async ({ page }) => {
  await page.goto("/#/firewall");
  const input = page.getByRole("textbox");
  const safe = page.getByTestId("safe-text");
  await input.fill("Client: Sarah Martin");
  await page.getByRole("button", { name: "Check text" }).click();
  await expect(safe).toContainText("[PERSON_001]");
  let n = 0;
  await page.route("**/text/redact", async (r) => { if (n++ === 0) await new Promise((x) => setTimeout(x, 2000)); await r.continue(); });
  const value = page.getByRole("button", { name: "Sarah Martin" });
  await value.click(); // visible: slow answer
  await value.click(); // masked again: fast answer
  await page.waitForTimeout(3000);
  await expect(value).toHaveAttribute("aria-pressed", "true");
  await expect(safe).toHaveText("Client: [PERSON_001]");
  n = 0;
  await page.getByRole("button", { name: "Check text" }).click();
  await page.waitForTimeout(700);
  await input.fill("Another text");
  await page.waitForTimeout(2500);
  await expect(safe).not.toContainText("PERSON_001");
  await expect(page.getByRole("button", { name: "Copy protected text" })).toBeDisabled();
});

test("closing the tab deletes the original video from the temporary folder", async ({ page, context }, info) => {
  const clip = info.outputPath("clip.mp4");
  execFileSync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=white:size=640x360:rate=5:duration=1", "-pix_fmt", "yuv420p", clip]);
  const other = await context.newPage();
  await other.goto("/#/video");
  const [poll] = await Promise.all([other.waitForRequest(/\/jobs\/[0-9a-f]{32}$/), other.getByLabel("Choose a video").setInputFiles(clip)]);
  const id = poll.url().slice(-32);
  await expect(other.getByText("Frames checked")).toBeVisible();
  await page.goto("/");
  const status = () => page.evaluate(async (job) => {
    const { token } = (await (await fetch("/api/v1/session")).json()) as { token: string };
    return (await fetch(`/api/v1/jobs/${job}`, { headers: { "X-PM-Token": token } })).status;
  }, id);
  expect(await status()).toBe(200);
  await other.close({ runBeforeUnload: false });
  await expect.poll(status, { timeout: 10_000 }).toBe(404);
});

test("the options, the text that was read and the doubts are shown", async ({ page }) => {
  await page.goto("/#/screenshot");
  await page.getByTestId("options").locator("summary").click();
  await page.getByTestId("options-keywords").fill("meeting");
  await page.getByLabel("Choose a file").setInputFiles("../backend/tests/data/arabic_note.png");
  const findings = page.getByTestId("finding");
  await expect(findings.filter({ hasText: "Tunisian identity card" })).toHaveCount(1);
  await expect(findings.filter({ hasText: "Deduced from a label" }).first()).toBeVisible();
  await page.getByTestId("reading").locator("summary").click();
  await page.getByRole("button", { name: "Show the text" }).click();
  await expect(page.getByTestId("reading-lines")).toContainText("09612345");

  // A picture without text is not called safe.
  await page.getByRole("button", { name: "Start over" }).click();
  const blank = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    [canvas.width, canvas.height] = [600, 300];
    canvas.getContext("2d")?.fillRect(0, 0, 600, 300);
    return canvas.toDataURL("image/png").split(",")[1] ?? "";
  });
  await page.getByLabel("Choose a file").setInputFiles({ name: "blank.png", mimeType: "image/png", buffer: Buffer.from(blank, "base64") });
  await expect(page.getByTestId("limits")).toContainText("No text was read");
});

test("an identifier of the organisation is masked", async ({ page }) => {
  await page.goto("/#/screenshot");
  await page.getByTestId("options").locator("summary").click();
  await page.getByTestId("options-identifiers").fill("UTF-#\nnot a format");
  await page.getByLabel("Choose a file").setInputFiles("../backend/tests/data/notepad_note.png");
  await expect(page.getByTestId("finding").filter({ hasText: "API key" })).toHaveCount(1);
  await expect(page.getByTestId("finding").filter({ hasText: "Password" })).toHaveCount(2);
  await expect(page.getByTestId("finding").filter({ hasText: "Your identifier" })).toHaveCount(1);
});
