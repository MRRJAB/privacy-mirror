import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const PICTURE = "../demo/media/developer-before.png"; // invented values
const ORIGIN = "http://127.0.0.1:4181";
const FILL = [96, 110, 132];

/** Every request of the page and of its workers. Anything that leaves the site is refused and reported. */
async function watch(page: Page) {
  const seen: { url: string; method: string }[] = [];
  const errors: string[] = [];
  await page.context().route("**/*", (route) => {
    const request = route.request();
    seen.push({ url: request.url(), method: request.method() });
    return request.url().startsWith(ORIGIN) ? route.continue() : route.abort();
  });
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  return { seen, errors, outside: () => seen.filter((r) => !r.url.startsWith(`${ORIGIN}/privacy-mirror/`) || r.method !== "GET") };
}
const analyse = async (page: Page) => {
  await page.locator("input[type=file]").setInputFiles(PICTURE);
  await expect(page.getByTestId("score")).toBeVisible();
};

test("the home page works from a subfolder, without any outside request", async ({ page }) => {
  const { errors, outside, seen } = await watch(page);
  await page.goto("./");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Think before you share.");
  expect(await page.content()).not.toMatch(/%[A-Z_]+%/);
  for (const image of await page.locator("img").all()) expect(await image.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  await page.getByRole("slider").fill("80");
  await expect(page.locator("#compare")).toHaveAttribute("style", /--at: 80%/);
  for (const name of ["og:image", "og:title", "og:description", "og:url"]) expect(await page.locator(`meta[property="${name}"]`).getAttribute("content")).toBeTruthy();
  expect((await page.request.get("social.png")).ok()).toBe(true);
  expect((await page.request.get("demo/")).ok()).toBe(true);
  for (const id of await page.locator("a[href^='#']").evaluateAll((all) => all.map((a) => a.getAttribute("href") ?? ""))) await expect(page.locator(id)).toHaveCount(1);
  expect(outside()).toEqual([]);
  expect(seen.length).toBeGreaterThan(4);
  expect(errors).toEqual([]);
  await page.getByRole("link", { name: "Try online" }).click();
  await expect(page.getByRole("button", { name: "Choose a file" })).toBeVisible();
});

test("a phone can read every page without moving sideways", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 720 });
  for (const path of ["./", "app/"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  }
});

test("a picture is really read, masked, exported and verified in the browser", async ({ page }) => {
  const { errors, outside } = await watch(page);
  await page.goto("app/");
  await analyse(page);
  const names = await page.getByTestId("finding").allTextContents();
  expect(names.length).toBeGreaterThanOrEqual(3);
  expect(names.join()).toMatch(/API key|token|Connection string/i);

  const boxes = await page.getByTestId("region").locator("rect:first-child").evaluateAll((all) => all.map((r) => ["x", "y", "width", "height"].map((k) => Number(r.getAttribute(k)))));
  await page.getByRole("button", { name: "Protect all" }).click();
  await expect(page.getByTestId("compare")).toBeVisible();
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export protected file" }).click();
  const file = readFileSync(await (await pending).path());
  expect(file.subarray(1, 4).toString()).toBe("PNG");
  for (const block of ["eXIf", "tEXt", "iTXt", "zTXt", "tIME"]) expect(file.includes(block)).toBe(false);

  // Every pixel of every mask, 3 px margin included, has the fill colour in the exported file.
  const foreign = await page.evaluate(async ([data, areas, fill]) => {
    const bitmap = await createImageBitmap(new Blob([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))]));
    const canvas = document.createElement("canvas");
    [canvas.width, canvas.height] = [bitmap.width, bitmap.height];
    const c = canvas.getContext("2d");
    if (!c) throw new Error("no canvas");
    c.drawImage(bitmap, 0, 0);
    return areas.reduce((sum, [x = 0, y = 0, w = 0, h = 0]) => {
      const px = c.getImageData(Math.max(0, x - 3), Math.max(0, y - 3), w + 3, h + 3).data;
      return sum + px.filter((v, i) => i % 4 < 3 && v !== fill[i % 4]).length;
    }, 0);
  }, [file.toString("base64"), boxes, FILL] as const);
  expect(foreign).toBe(0);

  await page.getByRole("button", { name: "Run verification" }).click();
  const report = page.getByTestId("report").locator("li");
  await expect(report).toHaveCount(3);
  await expect(report.first()).toHaveAttribute("data-status", "pass");
  await expect(report.last()).toHaveAttribute("data-status", "pass");
  expect(outside()).toEqual([]);
  expect(errors).toEqual([]);
});

test("the analysis works offline, sends nothing and leaves nothing behind", async ({ page, context }) => {
  const { seen } = await watch(page);
  await page.goto("app/");
  await analyse(page); // loads the engine
  const before = seen.length;
  await context.setOffline(true);
  await page.getByRole("button", { name: "Start over" }).click();
  await analyse(page);
  await page.getByRole("button", { name: "Protect all" }).click();
  await expect(page.getByTestId("compare")).toBeVisible();
  expect(seen.slice(before).filter((r) => !r.url.endsWith(".woff2"))).toEqual([]); // a font of the site can be asked late
  await context.setOffline(false);
  const kept = await page.evaluate(async () => ({
    databases: (await indexedDB.databases()).length, caches: (await caches.keys()).length, cookies: document.cookie, session: sessionStorage.length,
    local: Object.entries(localStorage),
  }));
  expect(kept).toMatchObject({ databases: 0, caches: 0, cookies: "", session: 0 });
  expect(kept.local.map(([key]) => key)).toEqual(["privacy-mirror.preferences"]);
  expect(Object.keys(JSON.parse(kept.local[0]?.[1] ?? "{}") as object).sort()).toEqual(["language", "mode", "padding", "policy", "style", "theme"]);
});

test("the page and its workers cannot reach another site", async ({ page }) => {
  // Not intercepted here: the refusal must come from the security policy of the page, not from the test.
  const left: string[] = [];
  page.context().on("request", (r) => !r.url().startsWith(ORIGIN) && !r.url().startsWith("blob:") && left.push(r.url()));
  await page.goto("app/");
  const blocked = await page.evaluate(async () => {
    const target = "http://127.0.0.1:9/";
    const direct = await new Promise<string>((resolve) => {
      document.addEventListener("securitypolicyviolation", (e) => resolve(e.effectiveDirective), { once: true });
      fetch(target).catch(() => setTimeout(() => resolve("no violation"), 500));
    });
    const code = `self.addEventListener("securitypolicyviolation", (e) => postMessage(e.effectiveDirective)); fetch("${target}").catch(() => setTimeout(() => postMessage("no violation"), 500));`;
    const worker = new Worker(URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
    return [direct, await new Promise((resolve) => { worker.onmessage = (e) => resolve(e.data); })];
  });
  expect(blocked).toEqual(["connect-src", "connect-src"]);
});

test("paste, own mask, undo, and a clear message for a wrong file", async ({ page }) => {
  await page.goto("app/");
  await page.locator("input[type=file]").setInputFiles({ name: "x.png", mimeType: "image/png", buffer: Buffer.from("not a picture") });
  await expect(page.getByRole("alert")).toContainText("Unsupported file");
  const data = readFileSync(PICTURE).toString("base64");
  await page.evaluate((base64) => {
    const clipboardData = new DataTransfer();
    clipboardData.items.add(new File([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], "image.png", { type: "image/png" }));
    window.dispatchEvent(new ClipboardEvent("paste", { clipboardData }));
  }, data);
  await expect(page.getByTestId("score")).toBeVisible();
  const count = await page.getByTestId("region").count();
  await page.getByRole("button", { name: "Add a mask" }).click();
  const box = await page.locator("svg[viewBox]").filter({ has: page.getByTestId("region") }).boundingBox();
  if (!box) throw new Error("no canvas");
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.85);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.8, box.y + box.height * 0.95);
  await page.mouse.up();
  await expect(page.getByTestId("region")).toHaveCount(count + 1);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByTestId("region")).toHaveCount(count);
  await expect(page.getByRole("combobox", { name: "Mask" }).locator("option")).toHaveText(["Opaque (recommended)", "Text label"]);
});

test("cancelling stops the analysis, and the next one works", async ({ page }) => {
  await page.goto("app/");
  await page.locator("input[type=file]").setInputFiles(PICTURE);
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("button", { name: "Choose a file" })).toBeVisible();
  await analyse(page);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("an unknown address shows the not-found page", async ({ page }) => {
  expect((await page.goto("nothing/here"))?.status()).toBe(404);
  await expect(page.getByRole("heading")).toHaveText("This page does not exist.");
});

test("a Notepad window with labelled passwords and a key gives three findings", async ({ page }) => {
  await page.goto("app/");
  await page.locator("input[type=file]").setInputFiles("../backend/tests/data/notepad_note.png");
  await expect(page.getByTestId("score")).toBeVisible();
  await expect(page.getByTestId("finding").filter({ hasText: "Password" })).toHaveCount(2);
  await expect(page.getByTestId("finding").filter({ hasText: "API key" })).toHaveCount(1);
});

test("Arabic is read, and announced as less reliable", async ({ page }) => {
  const { outside } = await watch(page);
  await page.goto("app/");
  await page.locator("input[type=file]").setInputFiles("../backend/tests/data/arabic_note.png");
  await expect(page.getByTestId("finding").filter({ hasText: "Password" })).toHaveCount(1);
  await expect(page.getByText("Arabic is read less reliably")).toBeVisible();
  expect(outside()).toEqual([]);
});
