/** Text recognition with Tesseract.js in its own Web Worker. Every file it needs is served by this site. */
import { createWorker, OEM, PSM, type Worker } from "tesseract.js";
import type { Box, Line, Word } from "./document";

export type Script = "auto" | "latin" | "arabic";
/** Vowel signs, the letter stretcher and the direction marks: they would break a search. */
const INVISIBLE = /\p{Mn}|[\u0640\u200E\u200F\u202A-\u202E\u2066-\u2069]/gu;
const ARABIC = /[\u0620-\u064A]/g;
const home = () => new URL("ocr/", document.baseURI).href;
/** One worker for the Latin alphabets, another for Arabic, loaded only when it is needed. */
const workers = new Map<string, Promise<Worker>>();
let failed: ((reason: Error) => void) | null = null;

/** Measured on the tuning pictures (benchmarks/web_edition.py). */
export const TUNING = { psm: PSM.SPARSE_TEXT as PSM, languages: "eng+fra+deu", letter: 20, letterArabic: 14.5, margin: 0.25, smallest: 1, largest: 3, gain: 1.4, side: 6, doubt: 0.6, share: 0.12, arabicWord: 0.35, arabicLine: 0.6 };

async function start(languages: string): Promise<Worker> {
  const w = await createWorker(languages, OEM.LSTM_ONLY, {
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

async function engineFor(languages: string): Promise<Worker> {
  const known = workers.get(languages) ?? start(languages);
  workers.set(languages, known);
  return known.catch((e: unknown) => {
    if (workers.get(languages) === known) workers.delete(languages); // the next attempt loads it again
    throw new Error("The text recognition files could not be loaded. Check the connection, then try again.", { cause: e });
  });
}

export const ready = () => workers.has(TUNING.languages);

/** Ends the workers: the only way to stop a recognition that is running. */
export async function stop(): Promise<void> {
  const running = [...workers.values()];
  workers.clear();
  failed?.(new Error("Stopped."));
  await Promise.all(running.map(async (w) => (await w.catch(() => null))?.terminate()));
}

/** Text of 12 px is too small for Tesseract: the copy it reads is enlarged, with dark text on white. */
export function prepare(source: HTMLCanvasElement, letter: number): { canvas: HTMLCanvasElement; scale: number } {
  const { width, height } = source;
  const canvas = document.createElement("canvas");
  const from = source.getContext("2d", { willReadFrequently: true });
  const to = canvas.getContext("2d", { willReadFrequently: true });
  if (!from || !to) throw new Error("This browser cannot read the picture.");
  const original = from.getImageData(0, 0, width, height).data;
  const nearest = background(original, width, height);
  // The same size of letters for every screen: 12 px text is enlarged three times, text of a 4K screen is not.
  const wanted = letter / (letterHeight(original, nearest, width, height) || letter / 2);
  const scale = Math.min(Math.max(TUNING.smallest, Math.min(TUNING.largest, wanted)), Math.sqrt(15_000_000 / (width * height)));
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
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

/** Median height of the small letters, in pixels of the picture. 0 when there are too few shapes to tell. */
export function letterHeight(px: Uint8ClampedArray, nearest: Int32Array, width: number, height: number): number {
  const ink = new Uint8Array(width * height);
  for (let i = 0; i < ink.length; i++) {
    const [a, b] = [i * 4, (nearest[i] ?? 0) * 4];
    if (Math.max(Math.abs((px[a] ?? 0) - (px[b] ?? 0)), Math.abs((px[a + 1] ?? 0) - (px[b + 1] ?? 0)), Math.abs((px[a + 2] ?? 0) - (px[b + 2] ?? 0))) > 70) ink[i] = 1;
  }
  const heights: number[] = [];
  const stack: number[] = [];
  for (let first = 0; first < ink.length; first++) {
    if (!ink[first]) continue;
    let [x0, x1, y0, y1] = [width, 0, height, 0];
    stack.push(first);
    ink[first] = 0;
    for (let i = stack.pop(); i !== undefined; i = stack.pop()) {
      const [x, y] = [i % width, Math.floor(i / width)];
      [x0, x1, y0, y1] = [Math.min(x0, x), Math.max(x1, x), Math.min(y0, y), Math.max(y1, y)];
      for (const j of [x > 0 ? i - 1 : -1, x < width - 1 ? i + 1 : -1, i - width, i + width])
        if (ink[j]) {
          ink[j] = 0;
          stack.push(j);
        }
    }
    const [w, h] = [x1 - x0 + 1, y1 - y0 + 1];
    if (h >= 4 && h <= 60 && w >= 0.25 * h && w <= 1.6 * h) heights.push(h);
  }
  return heights.length < 8 ? 0 : heights.sort((a, b) => a - b)[Math.floor(heights.length / 2)] ?? 0;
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


const ARABIC_BLANK = 1.4; // heights of the line. Wider than that, it is another column
const letters = (s: string) => s.match(ARABIC)?.length ?? 0;
const middle = (b: Box): [number, number] => [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
const inside = (b: Box, [x, y]: [number, number]) => x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3];

async function recognise(languages: string, canvas: HTMLCanvasElement, scale: number): Promise<Line[]> {
  const engine = await engineFor(languages);
  const stopped = new Promise<never>((_, reject) => {
    failed = reject;
  });
  const { data } = await Promise.race([engine.recognize(canvas, {}, { text: false, blocks: true }), stopped]);
  return (data.blocks ?? []).flatMap((b) => b.paragraphs).flatMap((p) => p.lines).map(({ bbox, words }) => ({
    box: [bbox.x0 / scale, bbox.y0 / scale, bbox.x1 / scale, bbox.y1 / scale] satisfies Box,
    words: words.map((w) => ({
      text: w.text.replace(INVISIBLE, "").replace(/ا{2,}/g, "ا").trim(), confidence: w.confidence / 100,
      box: [w.bbox.x0 / scale, w.bbox.y0 / scale, w.bbox.x1 / scale, w.bbox.y1 / scale] satisfies Box,
    })).filter((w) => w.text),
  })).filter((l) => l.words.length > 0);
}

/** Tesseract often cuts an Arabic line between two words: pieces that are close belong together. */
function rejoined(lines: Line[]): Line[] {
  const out: Line[] = [];
  for (const line of [...lines].sort((a, b) => a.box[0] - b.box[0])) {
    const near = out.find(({ box: [, top, right, bottom] }) => {
      const size = Math.min(bottom - top, line.box[3] - line.box[1]);
      return Math.min(bottom, line.box[3]) - Math.max(top, line.box[1]) > 0.5 * size && line.box[0] - right < ARABIC_BLANK * Math.max(bottom - top, line.box[3] - line.box[1]);
    });
    if (!near) {
      out.push({ ...line });
      continue;
    }
    near.words = [...near.words, ...line.words];
    near.box = [near.box[0], Math.min(near.box[1], line.box[1]), Math.max(near.box[2], line.box[2]), Math.max(near.box[3], line.box[3])];
  }
  return out;
}

/** Arabic words from the Arabic reading, and the rest of the line, digits and Latin words, from the Latin one. */
function combine(latin: Line[], arabic: Line[]): Line[] {
  const known = latin.flatMap((l) => l.words);
  /** The Arabic model reads Arabic words everywhere: one only counts where the Latin reading is less sure. */
  const wins = (w: Word) => {
    const rivals = known.filter((k) => /[\p{L}\p{N}]/u.test(k.text) && (inside(w.box, middle(k.box)) || inside(k.box, middle(w.box))));
    const size = rivals.reduce((n, k) => n + k.text.length, 0);
    return size === 0 || w.confidence + TUNING.margin > rivals.reduce((n, k) => n + k.confidence * k.text.length, 0) / size;
  };
  const real = arabic.map((l) => ({ ...l, words: l.words.filter((w) => !letters(w.text) || wins(w)) })).filter((l) => {
    const words = l.words.filter((w) => letters(w.text));
    const count = words.reduce((n, w) => n + letters(w.text), 0);
    // A line of Latin text where one word was hard to read stays a line of Latin text.
    const sure = known.filter((k) => inside(l.box, middle(k.box)) && /\p{L}{3}/u.test(k.text) && k.confidence > 0.8).reduce((n, k) => n + k.text.length, 0);
    const mean = words.reduce((n, w) => n + w.confidence * letters(w.text), 0) / Math.max(1, count);
    return count >= 2 && count > sure && mean > TUNING.arabicLine;
  });
  const merged = rejoined(real).map((line): Line => {
    const own = line.words.filter((w) => letters(w.text) && w.confidence > TUNING.arabicWord - 0.2);
    const rest = latin.flatMap((l) => l.words).filter((w) => inside(line.box, middle(w.box)) && !own.some((o) => inside(o.box, middle(w.box)) || inside(w.box, middle(o.box))));
    const seen = line.words.filter((w) => !letters(w.text) && !rest.some((r) => inside(r.box, middle(w.box)) || inside(w.box, middle(r.box))));
    return { box: line.box, words: [...own, ...rest, ...seen] };
  });
  const left = latin.map((l) => ({ ...l, words: l.words.filter((w) => !merged.some((m) => inside(m.box, middle(w.box)))) })).filter((l) => l.words.length > 0);
  return [...left, ...merged];
}

/** `partial`: the Arabic reading was needed and could not be loaded, for example without a connection. */
export interface Read { lines: Line[]; partial: boolean }

export async function read(source: HTMLCanvasElement, loaded: () => void, script: Script = "auto"): Promise<Read> {
  await engineFor(TUNING.languages);
  loaded();
  const { canvas, scale } = prepare(source, TUNING.letter);
  const latin = await recognise(TUNING.languages, canvas, scale);
  const words = latin.flatMap((l) => l.words);
  const size = (list: Word[]) => list.reduce((n, w) => n + Math.min(w.text.length, 12), 0); // a key is one word, however long
  const doubtful = size(words.filter((w) => w.confidence < TUNING.doubt)) / Math.max(1, size(words));
  if (script === "latin" || (script === "auto" && doubtful < TUNING.share && words.length > 0)) return { lines: latin, partial: false };
  const second = prepare(source, TUNING.letterArabic);
  try {
    await engineFor("ara");
  } catch (e) {
    if (script === "arabic") throw e;
    return { lines: latin, partial: true };
  }
  return { lines: combine(latin, await recognise("ara", second.canvas, second.scale)), partial: false };
}
