import { describe, expect, it } from "vitest";
import { splitByRanges } from "../../src/features/codepoints";
import { decodeText } from "../../src/features/decodeText";
import { EMPTY, coverage, historyReducer, normalise, stillVisible, toRequest, type Region } from "../../src/features/studio/regions";
import { en } from "../../src/i18n/en";
import { ar, de, fr } from "../../src/i18n/others";
import { boxAt } from "../../src/features/tracks";
import type { Detection, VideoTrack } from "../../src/types";

const region = (id: string, masked = true): Region => ({ id, masked, detection: null, box: { x: 1, y: 2, width: 10, height: 10 } });
const PLACE: Record<string, number> = { a: 1, b: 101, c: 201 };
const detection = (id: string, severity: Detection["severity"]) => ({ id, severity, confidence: 0.9, bounding_box: { x: PLACE[id] ?? 0, y: 2, width: 10, height: 10 } }) as Detection;

describe("mask history", () => {
  it("undoes, redoes and drops the redo branch after a new edit", () => {
    let h = historyReducer(EMPTY, { type: "load", regions: [region("a")] });
    h = historyReducer(h, { type: "commit", regions: [] });
    h = historyReducer(h, { type: "undo" });
    expect(h.present.map((r) => r.id)).toEqual(["a"]);
    expect(historyReducer(h, { type: "redo" }).present).toEqual([]);
    h = historyReducer(h, { type: "commit", regions: [region("b")] });
    expect(h.future).toEqual([]);
    expect(historyReducer(h, { type: "redo" })).toBe(h);
  });
  it("cannot undo past the analysis", () => {
    const h = historyReducer(EMPTY, { type: "load", regions: [region("a")] });
    expect(historyReducer(h, { type: "undo" })).toBe(h);
  });
});

describe("mask geometry", () => {
  it("accepts a rectangle drawn in any direction and keeps it inside the picture", () => {
    expect(normalise(50, 60, 10, 20, 100, 100)).toEqual({ x: 10, y: 20, width: 40, height: 40 });
    expect(normalise(-20, -5, 500, 500, 100, 80)).toEqual({ x: 0, y: 0, width: 100, height: 80 });
    expect(normalise(99, 99, 99, 99, 100, 100)).toEqual({ x: 96, y: 96, width: 4, height: 4 });
  });
  it("only sends the masks that are switched on", () => {
    expect(toRequest([region("a"), region("b", false)])).toHaveLength(1);
  });
  it("counts a deleted or switched off mask as still visible", () => {
    const all = [detection("a", "CRITICAL"), detection("b", "LOW"), detection("c", "HIGH")];
    expect(stillVisible([region("a"), region("b", false)], all).map((r) => r.severity)).toEqual(["LOW", "HIGH"]);
  });
});

describe("text ranges", () => {
  it("uses code points like the backend, not UTF-16 units", () => {
    const text = "👩‍💻 key abc end";
    const start = Array.from("👩‍💻 key ").length;
    const pieces = splitByRanges(text, [{ start, end: start + 3 }]);
    expect(pieces.map((p) => p.text)).toEqual(["👩‍💻 key ", "abc", " end"]);
    expect(pieces.map((p) => p.text).join("")).toBe(text);
  });
});

describe("video tracks", () => {
  const track = { first_frame: 5, last_frame: 20, boxes: [[5, 1, 1, 9, 9], [12, 4, 4, 9, 9]] } as unknown as VideoTrack;
  it("shows the last known position, and nothing outside the track", () => {
    expect(boxAt(track, 4)).toBeNull();
    expect(boxAt(track, 11)).toEqual([1, 1, 9, 9]);
    expect(boxAt(track, 20)).toEqual([4, 4, 9, 9]);
    expect(boxAt(track, 21)).toBeNull();
  });
});

describe("translations", () => {
  it("contain no unknown key and no empty text", () => {
    for (const d of [fr, de, ar]) for (const [k, v] of Object.entries(d)) {
      expect(en).toHaveProperty([k]);
      expect(v.trim()).not.toBe("");
    }
  });
});

describe("exposure after masking", () => {
  const secret = { ...detection("a", "CRITICAL"), bounding_box: { x: 100, y: 100, width: 200, height: 20 } } as Detection;
  const mask = (x: number, width = 200, y = 100): Region => ({ id: "a", masked: true, detection: secret, box: { x, y, width, height: 20 } });
  it("follows the position of the masks, not their origin", () => {
    expect(stillVisible([mask(100)], [secret])).toHaveLength(0);
    expect(stillVisible([mask(100, 200, 300)], [secret])).toHaveLength(1); // moved away
    expect(stillVisible([mask(100, 120)], [secret])).toHaveLength(1); // made too small
    expect(stillVisible([{ ...mask(90, 120), id: "x" }, { ...mask(205, 120), id: "y" }], [secret])).toHaveLength(0); // two masks side by side
    expect(stillVisible([mask(103)], [secret], "opaque", 3)).toHaveLength(0); // the margin counts
  });
  it("does not trust blur for serious findings", () => {
    expect(stillVisible([mask(100)], [secret], "blur")).toHaveLength(1);
    expect(coverage({ x: 0, y: 0, width: 10, height: 10 }, [{ x: 0, y: 0, width: 5, height: 10 }, { x: 0, y: 0, width: 10, height: 5 }])).toBe(0.75);
  });
});

describe("imported text files", () => {
  const bytes = (...b: number[]) => new Uint8Array(b).buffer;
  it("reads UTF-8 and UTF-16, and refuses what it cannot read", () => {
    expect(decodeText(new TextEncoder().encode("clé=é").buffer as ArrayBuffer)).toBe("clé=é");
    expect(decodeText(bytes(0xff, 0xfe, 0x70, 0, 0x61, 0))).toBe("pa");
    expect(decodeText(bytes())).toBe("");
    expect(() => decodeText(bytes(0x70, 0, 0x61, 0))).toThrow(/binary/);
    expect(() => decodeText(bytes(0xe9, 0x20))).toThrow(/UTF-8/);
  });
});
