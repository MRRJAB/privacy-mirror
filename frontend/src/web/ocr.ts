/** Text recognition with Tesseract.js in its own Web Worker. Every file it needs is served by this site. */
import { createWorker, OEM, PSM, type Worker } from "tesseract.js";
import type { Line } from "./document";

const home = () => new URL("ocr/", document.baseURI).href;
let worker: Promise<Worker> | null = null;
let failed: ((reason: Error) => void) | null = null;

/** Measured on the tuning pictures (benchmarks/web_edition.py). */
export const TUNING = { psm: PSM.SPARSE_TEXT as PSM, scale: 2, gain: 1.4, side: 6 };

async function start(): Promise<Worker> {
  const w = await createWorker("eng", OEM.LSTM_ONLY, {
    workerPath: `${home()}worker.min.js`,
    corePath: home(),
    langPath: home(),
    cacheMethod: "none", // nothing is written to IndexedDB
    // A blob worker inherits the Content-Security-Policy of the page: it cannot open a connection to another site.
    workerBlobURL: true,
    errorHandler: (e: unknown) => failed?.(new Error(typeof e === "string" ? e : "The text recognition engine stopped.")),
  });
  await w.setParameters({ tessedit_pageseg_mode: TUNING.psm, user_defined_dpi: "200", tessedit_do_invert: "0" });
  return w;
}

export const ready = () => worker !== null;

/** Ends the worker: the only way to stop a recognition that is running. */
export async function stop(): Promise<void> {
  const current = worker;
  worker = null;
  failed?.(new Error("Stopped."));
  await (await current?.catch(() => null))?.terminate();
}

/** Text of 12 px is too small for Tesseract: the copy it reads is enlarged, with dark text on white. */
export function prepare(source: HTMLCanvasElement): { canvas: HTMLCanvasElement; scale: number } {
  const { width, height } = source;
  const scale = Math.min(TUNING.scale, Math.sqrt(15_000_000 / (width * height)));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const from = source.getContext("2d", { willReadFrequently: true });
  const to = canvas.getContext("2d", { willReadFrequently: true });
  if (!from || !to) throw new Error("This browser cannot read the picture.");
  const original = from.getImageData(0, 0, width, height).data;
  const nearest = background(original, width, height);
  to.imageSmoothingQuality = "high";
  to.drawImage(source, 0, 0, canvas.width, canvas.height);
  const image = to.getImageData(0, 0, canvas.width, canvas.height);
  const px = image.data;
  for (let y = 0, i = 0; y < canvas.height; y++) {
    const row = Math.min(height - 1, Math.floor(y / scale)) * width;
    for (let x = 0; x < canvas.width; x++, i += 4) {
      const b = (nearest[row + Math.min(width - 1, Math.floor(x / scale))] ?? 0) * 4;
      const distance = Math.max(
        Math.abs((px[i] ?? 0) - (original[b] ?? 0)), Math.abs((px[i + 1] ?? 0) - (original[b + 1] ?? 0)), Math.abs((px[i + 2] ?? 0) - (original[b + 2] ?? 0)),
      );
      px[i] = px[i + 1] = px[i + 2] = 255 - Math.min(255, distance * TUNING.gain);
    }
  }
  to.putImageData(image, 0, 0);
  return { canvas, scale };
}

/**
 * For each pixel, the index of the closest pixel of a plain area: its background. A plain area is a square without any
 * contrast, larger than the strokes of ordinary text. This works for light and dark themes, buttons and chat bubbles.
 */
export function background(px: Uint8ClampedArray, width: number, height: number, side = TUNING.side): Int32Array {
  const edges = new Int32Array((width + 1) * (height + 1)); // summed-area table of the contrasted pixels
  const differs = (a: number, b: number) =>
    Math.abs((px[a] ?? 0) - (px[b] ?? 0)) + Math.abs((px[a + 1] ?? 0) - (px[b + 1] ?? 0)) + Math.abs((px[a + 2] ?? 0) - (px[b + 2] ?? 0)) > 18;
  for (let y = 0; y < height; y++)
    for (let x = 0, sum = 0; x < width; x++) {
      const i = (y * width + x) * 4;
      if ((x > 0 && differs(i, i - 4)) || (y > 0 && differs(i, i - width * 4))) sum++;
      edges[(y + 1) * (width + 1) + x + 1] = sum + (edges[y * (width + 1) + x + 1] ?? 0);
    }
  const nearest = new Int32Array(width * height).fill(-1);
  const distance = new Uint16Array(width * height).fill(60_000);
  for (let y = 0; y + side <= height; y++)
    for (let x = 0; x + side <= width; x++) {
      const [top, bottom] = [y * (width + 1) + x, (y + side) * (width + 1) + x];
      if ((edges[bottom + side] ?? 0) - (edges[bottom] ?? 0) - (edges[top + side] ?? 0) + (edges[top] ?? 0) > 0) continue;
      // Only the border of the square can be new, but a plain square is cheap to mark again.
      for (const i of [y * width + x, y * width + x + side - 1, (y + side - 1) * width + x, (y + side - 1) * width + x + side - 1]) {
        nearest[i] = i;
        distance[i] = 0;
      }
    }
  const take = (i: number, from: number) => {
    const d = (distance[from] ?? 0) + 1;
    if (d < (distance[i] ?? 0)) {
      distance[i] = d;
      nearest[i] = nearest[from] ?? -1;
    }
  };
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      if (x > 0) take(i, i - 1);
      if (y > 0) take(i, i - width);
    }
  for (let y = height - 1; y >= 0; y--)
    for (let x = width - 1; x >= 0; x--) {
      const i = y * width + x;
      if (x < width - 1) take(i, i + 1);
      if (y < height - 1) take(i, i + width);
    }
  return nearest.map((n) => Math.max(0, n)); // a photograph without any plain area: compared with its first pixel
}

export async function read(source: HTMLCanvasElement, loaded: () => void): Promise<Line[]> {
  worker ??= start();
  const mine = worker;
  const engine = await mine.catch((e: unknown) => {
    if (worker === mine) worker = null; // the next attempt loads it again
    throw new Error("The text recognition files could not be loaded. Check the connection, then try again.", { cause: e });
  });
  loaded();
  const { canvas, scale } = prepare(source);
  const stopped = new Promise<never>((_, reject) => {
    failed = reject;
  });
  const { data } = await Promise.race([engine.recognize(canvas, {}, { text: false, blocks: true }), stopped]);
  return (data.blocks ?? []).flatMap((b) => b.paragraphs).flatMap((p) => p.lines).map(({ bbox, words }) => ({
    box: [bbox.x0 / scale, bbox.y0 / scale, bbox.x1 / scale, bbox.y1 / scale],
    words: words.filter((w) => w.text.trim()).map((w) => ({
      text: w.text, box: [w.bbox.x0 / scale, w.bbox.y0 / scale, w.bbox.x1 / scale, w.bbox.y1 / scale],
    })),
  }));
}
