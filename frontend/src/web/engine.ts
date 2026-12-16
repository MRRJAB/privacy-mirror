/**
 * Stands in for services/api.ts in the browser edition (see vite.site.config.ts): the same calls, answered inside the
 * page instead of by the desktop engine. Nothing here sends a picture, a text or a result anywhere.
 */
import type { api as desktop } from "../services/api";
import type { BoundingBox, Capabilities, Category, Detection, EngineStatus, ImageAnalysis, Policy, RedactionStyle, Schemas, VerificationReport } from "../types";
import { actionFor, detect, extended, POLICIES, score } from "./detect";
import { fromOcr, spanBoxes, union, type Box, type Line } from "./document";
import { hiddenData, typeOf } from "./metadata";
import * as ocr from "./ocr";
import rules from "./rules.json";

export { download, message } from "../services/files";

const MAX_MB = 20;
const MAX_MEGAPIXELS = 16; // the largest canvas of mobile browsers
const FILL = rules.fill as [number, number, number];
const NAMES: Record<string, string> = { "image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP" };

async function open(file: Blob) {
  if (file.size > MAX_MB * 2 ** 20) throw new Error(`The file exceeds the ${MAX_MB} MB limit of the browser edition.`);
  const bytes = new Uint8Array(await file.arrayBuffer());
  const type = typeOf(bytes);
  if (!type) throw new Error("Unsupported file. Use a PNG, JPEG or WebP picture.");
  const bitmap = await createImageBitmap(new Blob([bytes], { type })).catch((e: unknown) => {
    throw new Error("This picture is damaged and cannot be opened.", { cause: e });
  });
  try {
    const { width, height } = bitmap;
    if (width * height > MAX_MEGAPIXELS * 1e6) throw new Error(`The picture exceeds the ${MAX_MEGAPIXELS} megapixel limit of the browser edition.`);
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (!context) throw new Error("This browser cannot read the picture.");
    context.fillStyle = "#fff"; // a transparent area can hide colours: they must not reach the exported file
    context.fillRect(0, 0, width, height);
    context.drawImage(bitmap, 0, 0);
    return { bytes, type, canvas, context };
  } finally {
    bitmap.close();
  }
}

/** Rounds outwards and clips: a rounded box is never smaller than the detected one. */
const toBox = ([x0, y0, x1, y1]: Box, width: number, height: number): BoundingBox => {
  const x = Math.min(Math.max(0, Math.floor(x0)), width - 1);
  const y = Math.min(Math.max(0, Math.floor(y0)), height - 1);
  return { x, y, width: Math.max(1, Math.min(width, Math.ceil(x1)) - x), height: Math.max(1, Math.min(height, Math.ceil(y1)) - y) };
};

const LOW = 0.7; // Tesseract is less sure of itself than the desktop engine
/** Reasons not to trust an empty result. Same meaning as backend/app/engines/detection/reading.py. */
function limitsOf(lines: Line[]): NonNullable<ImageAnalysis["limits"]> {
  const words = lines.flatMap((l) => l.words).filter((w) => w.text.length > 2);
  if (!lines.length) return ["no_text"];
  const length = words.reduce((n, w) => n + w.text.length, 0);
  const doubtful = words.filter((w) => w.confidence < LOW).reduce((n, w) => n + w.text.length, 0);
  return length > 0 && doubtful <= 0.25 * length ? [] : ["low_confidence"];
}
const readingOf = (lines: Line[]): ImageAnalysis["reading"] => {
  const words = lines.flatMap((l) => l.words);
  const text = words.map((w) => w.text).join("");
  const size = Math.max(1, text.length);
  return {
    lines: lines.length, unread: 0, confidence: words.reduce((sum, w) => sum + w.confidence * w.text.length, 0) / size,
    scripts: [...(/[A-Za-z]{2}/.test(text) ? ["latin" as const] : []), ...(/[\u0620-\u064A]{2}/.test(text) ? ["arabic" as const] : [])],
  };
};

const analyzeImage: typeof desktop.analyzeImage = async (file, policyId, mode, options, onEvent, signal) => {
  const started = performance.now();
  const policy = extended(POLICIES.find((p) => p.id === policyId) ?? (POLICIES[0] as Policy), options);
  const cancel = () => void ocr.stop();
  signal.addEventListener("abort", cancel);
  try {
    const { bytes, type, canvas } = await open(file);
    signal.throwIfAborted();
    const { width, height } = canvas;
    const stage = (name: string) => onEvent({ type: "stage", stage: name, status: "running" });
    if (!ocr.ready()) stage("load");
    let mark = performance.now();
    const { lines, partial } = await ocr.read(canvas, () => {
      mark = performance.now();
      stage("ocr");
    }, options.script);
    signal.throwIfAborted();
    const engines: EngineStatus[] = [{ name: "ocr", status: "ok", duration_ms: Math.round(performance.now() - mark) }];
    onEvent({ type: "text_regions", boxes: lines.map((l) => l.box) });
    stage("text");
    mark = performance.now();
    const doc = fromOcr(lines);
    const { found, context } = detect(doc, policy);
    const detections = found.flatMap((s): Detection[] => {
      const boxes = spanBoxes(doc, s.start, s.end);
      if (!boxes.length) return [];
      const line = Math.min(...boxes.map((b) => b[3] - b[1]));
      const [x0, y0, x1, y1] = union(boxes);
      return [{
        id: "", category: s.category, confidence: s.confidence, confidence_kind: s.kind, severity: s.severity, source: s.source,
        explanation: s.explanation, entity: s.entity ?? "", recommended_action: actionFor(s.severity),
        // Character positions are estimates and Tesseract draws tight boxes: the mask has to be a little larger.
        bounding_box: toBox([x0 - 0.25 * line, y0 - 0.3 * line, x1 + 0.25 * line, y1 + 0.3 * line], width, height),
      }];
    });
    const order = Object.keys(rules.weight); // INFO first, CRITICAL last
    const rank = (d: Detection) => order.indexOf(d.severity);
    detections.sort((a, b) => rank(b) - rank(a) || a.bounding_box.y - b.bounding_box.y || a.bounding_box.x - b.bounding_box.x);
    detections.forEach((d, i) => {
      d.id = `det_${i + 1}`;
    });
    engines.push({ name: "rules", status: "ok", duration_ms: Math.round(performance.now() - mark) });
    onEvent({ type: "detections", items: detections });
    const metadata = hiddenData(bytes, type);
    const limits = [...limitsOf(lines), ...(partial ? ["incomplete" as const] : [])];
    const reading = readingOf(lines);
    const risk = score([...detections, ...metadata.map((m) => ({ severity: m.severity, confidence: 1 }))], limits);
    const result: ImageAnalysis = {
      width, height, format: NAMES[type] ?? type, mode, policy_id: policy.id, detections, metadata, engines, context,
      risk: { ...risk, remaining: detections.length }, duration_ms: Math.round(performance.now() - started),
      warnings: reading?.scripts?.includes("arabic") ? ["Arabic is read less reliably in this edition. Check every Arabic line yourself."] : [], limits, reading,
    };
    onEvent({ type: "result", result });
  } finally {
    signal.removeEventListener("abort", cancel);
  }
};

/** The text of the picture, for the inspection panel. Read again on request: the result of an analysis never holds it. */
const extractText: typeof desktop.extractText = async (file, script = "auto") => {
  const { canvas } = await open(file);
  const { lines } = await ocr.read(canvas, () => undefined, script);
  const doc = fromOcr(lines);
  return {
    text: doc.text, lines: doc.rows.length,
    items: doc.segments.map((s) => {
      const words = lines.flatMap((l) => l.words).filter((w) => doc.text.slice(s.start, s.end).includes(w.text) && w.box[0] >= s.x0 - 1 && w.box[2] <= s.x1 + 1 && Math.abs((w.box[1] + w.box[3]) / 2 - s.y) < (s.height ?? 20));
      const [box] = spanBoxes(doc, s.start, s.end);
      return {
        text: doc.text.slice(s.start, s.end), confidence: words.length ? Math.min(...words.map((w) => w.confidence)) : 0,
        bounding_box: toBox(box ?? [0, 0, 1, 1], canvas.width, canvas.height),
      };
    }),
  };
};

const encode = (canvas: HTMLCanvasElement, format: string) =>
  new Promise<Blob>((resolve, reject) => {
    const type = `image/${format}`;
    canvas.toBlob((b) => {
      if (b?.type === type) resolve(b);
      else reject(new Error(b ? `This browser cannot write ${format.toUpperCase()} files. Choose PNG.` : "This browser could not write the picture."));
    }, type, 0.92);
  });

/** Overwrites the pixels, then writes a new file from the pixels alone. */
const redactImage: typeof desktop.redactImage = async (file, options) => {
  const { canvas, context } = await open(file);
  const padding = options.padding ?? 3;
  const areas = (options.regions ?? []).map(({ bounding_box: b, category }) => ({
    category, box: toBox([b.x - padding, b.y - padding, b.x + b.width + padding, b.y + b.height + padding], canvas.width, canvas.height),
  }));
  context.fillStyle = `rgb(${FILL.join(" ")})`;
  for (const { box } of areas) context.fillRect(box.x, box.y, box.width, box.height);
  if (options.style === "label") for (const { box, category } of areas) label(context, box, category ?? "MANUAL");
  return encode(canvas, options.format ?? "png");
};

const LABELS = rules.labels as Partial<Record<Category, string>>;
function label(c: CanvasRenderingContext2D, box: BoundingBox, category: Category) {
  const text = LABELS[category] ?? "PRIVATE INFORMATION";
  c.fillStyle = "#fff";
  c.textAlign = "center";
  c.textBaseline = "middle";
  for (let size = Math.min(22, Math.floor(box.height * 0.7)); size > 6; size--) {
    c.font = `600 ${size}px system-ui, sans-serif`;
    if (c.measureText(text).width > box.width - 6) continue;
    c.fillText(text, box.x + box.width / 2, box.y + box.height / 2);
    break;
  }
  c.fillStyle = `rgb(${FILL.join(" ")})`;
}

/** Same test as backend/app/engines/verification/image.py: only the fill colour, or white letters on it, may remain. */
function isFlat(c: CanvasRenderingContext2D, box: BoundingBox, style: RedactionStyle): boolean {
  const b = toBox([box.x, box.y, box.x + box.width, box.y + box.height], c.canvas.width, c.canvas.height);
  const inset = b.width > 4 && b.height > 4 ? 2 : 0;
  const { data } = c.getImageData(b.x + inset, b.y + inset, b.width - 2 * inset, b.height - 2 * inset);
  let off = 0;
  let foreign = 0;
  for (let i = 0; i < data.length; i += 4) {
    const v = FILL.map((f, k) => (data[i + k] ?? 0) - f);
    if (v.some((d) => Math.abs(d) > 14)) off++;
    const blend = FILL.reduce((sum, f, k) => sum + (v[k] ?? 0) / (255 - f), 0) / 3;
    if (blend < -0.15 || FILL.some((f, k) => Math.abs((v[k] ?? 0) - blend * (255 - f)) > 42)) foreign++;
  }
  const total = data.length / 4;
  return style === "label" ? off / total < 0.6 && foreign / total < 0.01 : off / total < 0.002;
}

const mostlyInside = (b: BoundingBox, o: BoundingBox) => {
  const w = Math.min(b.x + b.width, o.x + o.width) - Math.max(b.x, o.x);
  const h = Math.min(b.y + b.height, o.y + o.height) - Math.max(b.y, o.y);
  return w > 0 && h > 0 && w * h > 0.5 * b.width * b.height;
};

/** Opens the exported file again and analyses it like any other picture. */
const verifyImage: typeof desktop.verifyImage = async (file, options) => {
  const regions = options.regions ?? [];
  const style = options.style ?? "opaque";
  const results: ImageAnalysis[] = [];
  await analyzeImage(file, options.policy_id ?? "default", options.mode ?? "intelligent", options.detection ?? {}, (e) => {
    if (e.type === "result") results.push(e.result);
  }, new AbortController().signal);
  const [analysis] = results;
  if (!analysis) throw new Error("The verification stopped before it was complete.");
  const { context } = await open(file);
  const bad = regions.filter((r) => !isFlat(context, r.bounding_box, style)).length;
  const ours = (d: Detection) => style === "label" && ["CONFIDENTIAL_MARKING", "PERSON_NAME"].includes(d.category)
    && regions.some((r) => mostlyInside(d.bounding_box, r.bounding_box)); // a replacement label is not a leak
  const residual = analysis.detections.filter((d) => !ours(d));
  const serious = residual.filter((d) => d.recommended_action === "REDACT").length;
  const kept = analysis.metadata.map((m) => m.category);
  const checks: VerificationReport["checks"] = [
    {
      name: "masked_regions", status: bad ? "fail" : "pass",
      detail: bad ? `${bad} of ${regions.length} region(s) still show picture content.` : `${regions.length} masked region(s) contain no original pixels.`,
    },
    {
      name: "readable_content", status: serious ? "warn" : "pass",
      detail: serious ? `${serious} sensitive item(s) are still readable.`
        : residual.length ? `${residual.length} low-risk item(s) are still readable.` : "The rules of this edition found nothing that should still be masked.",
    },
    {
      name: "metadata", status: kept.length ? "fail" : "pass",
      detail: kept.length ? `Metadata remains: ${kept.join(", ")}` : "No EXIF, XMP, IPTC, date or comment block in the file.",
    },
  ];
  if (analysis.limits?.length && !(analysis.limits.length === 1 && analysis.limits[0] === "no_text"))
    checks.push({ name: "reading", status: "warn", detail: "Part of the remaining text could not be read well: look at it yourself." });
  return {
    checks, residual, metadata: analysis.metadata, risk: score(residual, analysis.limits),
    disclaimer: "Automated verification is an additional control, not a guarantee. Review the file before sharing it.",
  };
};

const CAPABILITIES: Capabilities = {
  version: __APP_VERSION__, platform: "web",
  capabilities: [
    { name: "ocr", available: true, required: true, detail: "Tesseract.js, Latin alphabets and Arabic, in this browser" },
    { name: "rules", available: true, required: true, detail: "Secrets, personal and financial patterns" },
  ],
  modes: { fast: true, intelligent: true, advanced: false },
  limits: { image_mb: MAX_MB, image_mp: MAX_MEGAPIXELS },
};

export const api = {
  capabilities: () => Promise.resolve(CAPABILITIES),
  policies: () => Promise.resolve(POLICIES),
  risk: (body: Schemas["RiskRequest"]) => Promise.resolve(score(body.remaining ?? [], body.limits)),
  analyzeImage, redactImage, verifyImage, extractText,
} satisfies Partial<typeof desktop>;
