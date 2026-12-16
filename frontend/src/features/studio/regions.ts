import type { BoundingBox, Detection, RedactionStyle, Schemas } from "../../types";

/** A mask proposed by a detector or drawn by the user. `masked` says whether it will be applied. */
export interface Region {
  id: string;
  box: BoundingBox;
  detection: Detection | null;
  masked: boolean;
}

export interface History {
  past: Region[][];
  present: Region[];
  future: Region[][];
}
export type Action =
  | { type: "load"; regions: Region[] }
  | { type: "commit"; regions: Region[] }
  | { type: "undo" }
  | { type: "redo" };

export const EMPTY: History = { past: [], present: [], future: [] };

export function historyReducer(h: History, a: Action): History {
  switch (a.type) {
    case "load":
      return { past: [], present: a.regions, future: [] };
    case "commit":
      return { past: [...h.past.slice(-99), h.present], present: a.regions, future: [] };
    case "undo": {
      const previous = h.past.at(-1);
      return previous ? { past: h.past.slice(0, -1), present: previous, future: [h.present, ...h.future] } : h;
    }
    case "redo": {
      const [next, ...rest] = h.future;
      return next ? { past: [...h.past, h.present], present: next, future: rest } : h;
    }
  }
}

export const fromDetections = (items: Detection[]): Region[] =>
  items.map((d) => ({ id: d.id, box: d.bounding_box, detection: d, masked: true }));

/** Integer rectangle, at least 4 px wide and high, entirely inside the picture. */
export function normalise(x0: number, y0: number, x1: number, y1: number, width: number, height: number): BoundingBox {
  const clamp = (v: number, max: number) => Math.min(Math.max(v, 0), max);
  const left = clamp(Math.floor(Math.min(x0, x1)), width - 4);
  const top = clamp(Math.floor(Math.min(y0, y1)), height - 4);
  return {
    x: left, y: top,
    width: Math.max(4, clamp(Math.ceil(Math.max(x0, x1)), width) - left),
    height: Math.max(4, clamp(Math.ceil(Math.max(y0, y1)), height) - top),
  };
}

export const toRequest = (regions: Region[]): Schemas["RedactionRegion"][] =>
  regions.filter((r) => r.masked).map((r) => ({ bounding_box: r.box, category: r.detection?.category ?? "MANUAL" }));

/** Share of a rectangle hidden by a set of masks, each enlarged by the margin. */
export function coverage(target: BoundingBox, masks: BoundingBox[], margin = 0): number {
  const right = target.x + target.width;
  const bottom = target.y + target.height;
  const boxes = masks
    .map((m) => [Math.max(target.x, m.x - margin), Math.max(target.y, m.y - margin), Math.min(right, m.x + m.width + margin), Math.min(bottom, m.y + m.height + margin)] as const)
    .filter(([x0, y0, x1, y1]) => x1 > x0 && y1 > y0);
  const xs = [...new Set(boxes.flatMap((b) => [b[0], b[2]]))].sort((a, b) => a - b);
  const ys = [...new Set(boxes.flatMap((b) => [b[1], b[3]]))].sort((a, b) => a - b);
  let hidden = 0;
  for (let i = 1; i < xs.length; i++)
    for (let j = 1; j < ys.length; j++) {
      const [x0 = 0, x1 = 0, y0 = 0, y1 = 0] = [xs[i - 1], xs[i], ys[j - 1], ys[j]];
      if (boxes.some((b) => b[0] <= x0 && b[2] >= x1 && b[1] <= y0 && b[3] >= y1)) hidden += (x1 - x0) * (y1 - y0);
    }
  return hidden / (target.width * target.height);
}

/**
 * Findings that a reader of the file can still see. The position of the masks decides, not their origin: a mask that was
 * moved away hides nothing. Blur and pixelation can be reversed, so serious findings stay counted under them.
 */
export const stillVisible = (regions: Region[], all: Detection[], style: RedactionStyle = "opaque", margin = 0): Schemas["RiskItem"][] => {
  const masks = regions.filter((r) => r.masked).map((r) => r.box);
  const weak = style === "blur" || style === "pixelate";
  return all
    .filter((d) => (weak && (d.severity === "CRITICAL" || d.severity === "HIGH")) || coverage(d.bounding_box, masks, margin) < 0.98)
    .map((d) => ({ severity: d.severity, confidence: d.confidence }));
};
