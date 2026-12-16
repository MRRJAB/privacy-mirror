import { describe, expect, it } from "vitest";
import { context, detect, merge, names, personal, POLICIES, score, secrets } from "../../src/web/detect";
import { cells, fromOcr, fromText, spanBoxes, type Box } from "../../src/web/document";
import { fields } from "../../src/web/fields";
import parity from "./rules-parity.json";

describe("browser rules", () => {
  it.each(parity.map((p) => [p.pieces.join(""), p.spans] as const))("answers like the Python engine: %.40s", (text, expected) => {
    const d = fromText(text);
    const found = merge([...personal(d), ...secrets(d), ...names(d), ...fields(d), ...context(d)]);
    const show = (list: (readonly [string, number, number])[]) => list.map(([c, a, b]) => `${c}: ${text.slice(a, b)}`);
    expect(show(found.map((s) => [s.category, s.start, s.end] as const))).toEqual(show(expected as [string, number, number][]));
  });

  it("stays quiet and scores zero on harmless text", () => {
    const policy = POLICIES[0];
    if (!policy) throw new Error("no policy");
    expect(detect(fromText("The release starts on Thursday at 14:00. Version 2.14.3, 3 tickets open."), policy).found).toEqual([]);
    expect(score([]).score).toBe(0);
    expect(score([{ severity: "CRITICAL", confidence: 0.9 }]).level).toBe("CRITICAL");
  });

  it("splits a table row into cells, and maps a value to its pixels", () => {
    const word = (text: string, x: number): { text: string; confidence: number; box: Box } => ({ text, confidence: 0.9, box: [x, 0, x + text.length * 10, 20] });
    const line = { box: [0, 0, 600, 20] as Box, words: [word("Julie", 0), word("Morel", 60), word("48,000", 400), word("EUR", 470)] };
    expect(cells([line])).toHaveLength(2);
    const d = fromOcr([line]);
    expect(d.text).toBe("Julie Morel   48,000 EUR");
    expect(spanBoxes(d, d.text.indexOf("48"), d.text.length)).toEqual([[400, 0, 500, 20]]);
  });

  it("stays fast on hostile text", () => {
    for (const text of ["a.".repeat(20_000), "1 ".repeat(20_000), "A1".repeat(20_000), "password ".repeat(5_000), "-----BEGIN PRIVATE KEY-----\n".repeat(2_000)]) {
      const start = performance.now();
      const d = fromText(text);
      merge([...personal(d), ...secrets(d), ...names(d), ...fields(d), ...context(d)]);
      expect(performance.now() - start, text.slice(0, 12)).toBeLessThan(4_000);
    }
  }, 60_000);
});
