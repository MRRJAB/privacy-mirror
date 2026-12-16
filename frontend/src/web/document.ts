/** Text with geometry. Same model as backend/app/detectors/document.py and ocr/layout.py. Offsets are UTF-16 units. */
import rules from "./rules.json";

export type Box = [number, number, number, number]; // x0, y0, x1, y1
export interface Segment { start: number; end: number; x0: number; x1: number; row: number; y: number; height?: number; rtl?: boolean }
export interface Doc { text: string; shadow: string; segments: Segment[]; rows: Segment[][]; chars: (Box | null)[] | null }
export interface Word { text: string; box: Box; confidence: number }
export interface Line { words: Word[]; box: Box }

const GAP = "   ";
const ARABIC = /[\u0620-\u064A]/;
const GLUE = 0.35; // of a character
const SHADOW = rules.shadow as Record<string, string>;

const DIGITS = rules.fields.digits as Record<string, string>;
/** More Arabic letters than Latin ones. */
export const rightToLeft = (text: string) => 2 * (text.match(/[\u0600-\u06FF]/g)?.length ?? 0) > (text.match(/\p{L}/gu)?.length ?? 0);

function doc(read: string, segments: Segment[], chars: Doc["chars"]): Doc {
  const text = read.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, (c) => DIGITS[c] ?? c);
  const rows: Segment[][] = [];
  for (const s of segments) (rows[s.row] ??= []).push(s);
  return {
    text, segments, chars, shadow: text.replace(/[^]/g, (c) => SHADOW[c] ?? c),
    rows: Array.from(rows, (r) => (r ?? []).sort((a, b) => a.x0 - b.x0)), // Array.from also fills the empty rows
  };
}

/** Plain text: one row per line, cells split on tabs, pipes or runs of spaces. */
export function fromText(text: string): Doc {
  const segments: Segment[] = [];
  let offset = 0;
  text.split("\n").forEach((line, row) => {
    const tabular = line.includes("\t");
    for (const m of line.matchAll(/[^\t|]+?(?=\s{2,}|\t|\||$)/g)) {
      const body = m[0].trim();
      if (!body) continue;
      const start = m.index + m[0].length - m[0].trimStart().length;
      const x0 = tabular ? (line.slice(0, start).split("\t").length - 1) * 1000 : start;
      segments.push({ start: offset + start, end: offset + start + body.length, x0, x1: x0 + body.length, row, y: row });
    }
    offset += line.length + 1;
  });
  return doc(text, segments, null);
}

/**
 * One box per character inside a word. The font is unknown: each box covers the place of the character in a proportional
 * font and in a fixed-width one, so that a mask starting inside a word is a little too wide rather than too short.
 */
export function spread(word: Pick<Word, "text" | "box">): Box[] {
  const { box } = word;
  const boxes = leftToRight(word);
  // In Arabic, the first letter is the rightmost one.
  return /[\u0600-\u06FF]/.test(word.text) ? boxes.map((b): Box => [box[0] + box[2] - b[2], b[1], box[0] + box[2] - b[0], b[3]]) : boxes;
}

function leftToRight({ text, box }: Pick<Word, "text" | "box">): Box[] {
  const weights = Array.from({ length: text.length }, (_, i) => {
    const c = text[i] ?? "";
    return "iIl1.,:;'|!()[]{}jtfr ".includes(c) ? 0.6 : "mwMW@%".includes(c) ? 1.4 : 1;
  });
  const width = box[2] - box[0];
  const unit = width / (weights.reduce((a, b) => a + b, 0) || 1);
  const fixed = width / (text.length || 1);
  let x = box[0];
  return weights.map((w, i) => {
    const b: Box = [Math.min(x, box[0] + i * fixed), box[1], Math.max(x + w * unit, box[0] + (i + 1) * fixed), box[3]];
    x += w * unit;
    return b;
  });
}

const height = (b: Box) => b[3] - b[1];
const middle = (b: Box) => (b[1] + b[3]) / 2;
const median = (v: number[]) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)] ?? 0;
export const union = (boxes: Box[]): Box => [
  Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3])),
];

/** Words in the order of reading: from right to left for Arabic, except numbers and Latin words inside it. */
function inOrder(words: Word[]): Word[] {
  const sorted = [...words].sort((a, b) => a.box[0] - b.box[0]);
  if (!rightToLeft(words.map((w) => w.text).join(" "))) return sorted;
  const out: Word[] = [];
  let run: Word[] = [];
  const flush = () => {
    const first = run.findIndex((w) => /[\p{L}\p{N}]/u.test(w.text)); // the colon before a value stays before it
    out.push(...run.slice(0, Math.max(0, first)), ...run.slice(Math.max(0, first)).reverse());
    run = [];
  };
  for (const w of sorted.reverse()) {
    if (/[\u0620-\u064A]/.test(w.text)) {
      flush();
      out.push(w);
    } else run.push(w);
  }
  flush();
  return out;
}

/** Tesseract reads a table row as one line: a wide blank starts a new cell. */
export function cells(lines: Line[]): Line[] {
  return lines.flatMap((line) => {
    const size = median(line.words.map((w) => (w.box[2] - w.box[0]) / Math.max(1, w.text.length)));
    const groups: Word[][] = [];
    for (const w of [...line.words].sort((a, b) => a.box[0] - b.box[0])) {
      const last = groups.at(-1)?.at(-1);
      // Arabic letters are narrow: a normal blank looks wide next to them.
      const arabic = last ? [w, last].filter((x) => ARABIC.test(x.text)).length : 0;
      const blank = Math.max((arabic ? 3.2 : 2.2) * size, arabic === 2 ? 1.4 * height(line.box) : 0);
      if (last && w.box[0] - last.box[2] < blank) groups.at(-1)?.push(w);
      else groups.push([w]);
    }
    return groups.map((words) => ({ words: inOrder(words), box: union(words.map((w) => w.box)) }));
  });
}

export function fromOcr(read: Line[]): Doc {
  const lines = cells(read.filter((l) => l.words.length > 0));
  const typical = median(lines.map((l) => height(l.box)));
  const rows: Line[][] = [];
  for (const line of [...lines].sort((a, b) => middle(a.box) - middle(b.box))) {
    const last = rows.at(-1);
    const center = last ? last.reduce((sum, l) => sum + middle(l.box), 0) / last.length : 0;
    if (last && Math.abs(middle(line.box) - center) < 0.5 * Math.max(Math.min(typical, height(line.box)), 6)) last.push(line);
    else rows.push([line]);
  }
  let text = "";
  const chars: (Box | null)[] = [];
  const segments: Segment[] = [];
  const add = (s: string, boxes: (Box | null)[]) => {
    text += s;
    chars.push(...boxes);
  };
  rows.forEach((row, r) => {
    if (r) add("\n", [null]);
    row.sort((a, b) => a.box[0] - b.box[0]).forEach((line, i) => {
      if (i) add(GAP, [null, null, null]);
      const start = text.length;
      const size = median(line.words.map((w) => (w.box[2] - w.box[0]) / w.text.length));
      line.words.forEach((w, n) => {
        // Tesseract sometimes cuts a key at a hyphen: without a visible blank, it is one word.
        const previous = line.words[n - 1];
        const key = /^-(?=\S*\d)\S{11,}$/.test(w.text);
        const gap = previous ? Math.max(w.box[0] - previous.box[2], previous.box[0] - w.box[2]) : 0;
        if (previous && !key && gap > GLUE * size) add(" ", [null]);
        add(w.text, spread(w));
      });
      segments.push({ start, end: text.length, x0: line.box[0], x1: line.box[2], row: r, y: middle(line.box), height: height(line.box), rtl: rightToLeft(line.words.map((w) => w.text).join(" ")) });
    });
  });
  return doc(text, segments, chars);
}

/** One rectangle per visual line covered by the range. */
export function spanBoxes(d: Doc, start: number, end: number): Box[] {
  return d.segments.flatMap((s) => {
    const [a, b] = [Math.max(start, s.start), Math.min(end, s.end)];
    const boxes = b > a ? (d.chars ?? []).slice(a, b).filter((x) => x !== null) : [];
    return boxes.length ? [union(boxes)] : [];
  });
}

export const segmentAt = (d: Doc, pos: number) => d.segments.find((s) => pos >= s.start && pos < s.end) ?? null;
