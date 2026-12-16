/**
 * Values recognised because of their label. Same algorithm and same tables as backend/app/detectors/fields.py, where it
 * is explained. tests/unit/web.test.ts compares the answers of both.
 */
import type { Category } from "../types";
import { segmentAt, type Doc, type Segment } from "./document";
import type { Span } from "./detect";
import rules from "./rules.json";
import { all, at, full, group, type Rx } from "./rx";
import { ibanLength, luhn, verify } from "./validators";

const F = rules.fields;
const X = F.rx as unknown as Record<keyof typeof F.rx, Rx>;
const SHAPES = F.shapes as unknown as Record<string, Rx>;
interface Entity { id: string; category: Category | null; title: string; value: string; confidence: number; bare: boolean; country: string | null; check: string | null }
interface Label { start: number; end: number; entity: Entity; name: string; exact: boolean }
type How = "sep" | "bare" | "cell";

const ENTITIES = new Map((F.entities as Entity[]).map((e) => [e.id, e]));
const LABELS = new Map((F.labels as [string, string, string, number][]).map(([key, id, name, size]) => [key, { entity: ENTITIES.get(id) as Entity, name, size }]));
const LONGEST = Math.max(...[...LABELS.keys()].map((k) => k.length)) + 1;
const STOP = new Set(F.stop);
const LINKS = new Set(F.links);
const USES = new Set(F.uses);
const STRONG = new Set(F.strong);
const NUMERIC = new Set(F.numeric);
const WORDY = new Set(F.wordy);
const deletions = (key: string) => Array.from({ length: key.length }, (_, i) => key.slice(0, i) + key.slice(i + 1));
const long = (key: string) => key.length >= (/^[\u0600-\u06FF]/.test(key) ? 6 : 7);
const NEAR = new Map<string, string>();
for (const key of LABELS.keys()) if (long(key)) for (const d of deletions(key)) if (!NEAR.has(d)) NEAR.set(d, key);

function oneEdit(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1 || a[0] !== b[0]) return false;
  let i = 0;
  while (i < Math.min(a.length, b.length) && a[i] === b[i]) i++;
  return a.slice(i + Number(a.length >= b.length)) === b.slice(i + Number(b.length >= a.length));
}
function nearest(key: string): string | null {
  if (key.length < 6) return null;
  for (const d of [key, ...new Set(deletions(key).sort())]) {
    const label = LABELS.has(d) ? d : NEAR.get(d);
    if (label && long(label) && oneEdit(key, label)) return label;
  }
  return null;
}

const FOLD = F.fold as Record<string, string>;
const folded = new Map<string, string>();
/** Lower case, no accent, usual OCR confusions merged. Keeps the length. */
export const fold = (text: string) => text.replace(/[^]/g, (c) => {
  let f = folded.get(c);
  if (f === undefined) {
    const base = c.normalize("NFD")[0] ?? c;
    const low = base.toLowerCase();
    f = FOLD[low] ?? (low.length === 1 ? low : base);
    folded.set(c, f);
  }
  return f;
});

const digits = (s: string) => s.replace(/\D/g, "").length;
const bare = (s: string) => s.replace(/[^\p{L}\p{N}_]/gu, "");
const rstrip = (s: string, chars: string) => {
  let end = s.length;
  while (end && chars.includes(s[end - 1] ?? "")) end--;
  return s.slice(0, end);
};
const words = (s: string) => s.split(/\s+/).filter(Boolean);

function findLabels(text: string, low: string): Label[] {
  const list = all(X.word, text).map((m) => [m.index, m.index + m[0].length] as const);
  const out: Label[] = [];
  for (let i = 0; i < list.length;) {
    let key = "";
    let best: { n: number; key: string; exact: boolean } | null = null;
    for (let n = 0; n < F.maxWords && i + n < list.length; n++) {
      const [start, end] = list[i + n] as readonly [number, number];
      const previous = list[i + n - 1]?.[1] ?? 0;
      if (n && (start - previous > 3 || all(X.break, text.slice(previous, start)).length)) break;
      key += low.slice(start, end);
      if (key.length > LONGEST) break;
      const known = LABELS.get(key);
      if (known && (n === 0 || key.length >= 5 || n + 1 === known.size)) best = { n, key, exact: true };
      else if (!best?.exact) {
        const near = nearest(key);
        if (near) best = { n, key: near, exact: false };
      }
    }
    if (!best) {
      const [start, end] = list[i] as readonly [number, number];
      const word = low.slice(start, end);
      const tail = word.length <= 32 ? F.compound.find((k) => word.endsWith(k)) : undefined;
      const known = tail ? LABELS.get(tail) : undefined;
      if (tail && known) out.push({ start: end - tail.length, end, entity: known.entity, name: known.name, exact: true });
      i++;
      continue;
    }
    const known = LABELS.get(best.key) as { entity: Entity; name: string };
    const end = list[i + best.n]?.[1] ?? 0;
    const suffix = (at(X.numero, text, end) ?? at(X.suffix, low, end))?.[0] ?? "";
    out.push({ start: list[i]?.[0] ?? 0, end: /[^ ._-]/.test(suffix) ? end + suffix.length : end, entity: known.entity, name: known.name, exact: best.exact });
    i += best.n + 1;
  }
  return out;
}

const isStop = (value: string) => {
  const list = value.split(/[\s,.:;!?'’"()]+/).filter(Boolean).map(fold);
  return at(X.reference, value) !== null || (list[0] !== undefined && STOP.has(list[0]));
};
function secretPart(text: string): string {
  if (text[0] && "\"'`".includes(text[0])) {
    const close = text.indexOf(text[0], 1);
    return text.slice(1, close > 0 ? close : text.length);
  }
  const stop = all(X.end, text)[0];
  return (stop ? text.slice(0, stop.index) : text).trimEnd();
}
function firstCharacters(text: string, count: number): string {
  let seen = 0;
  for (let i = 0; i < text.length; i++) if (text[i] !== " " && ++seen === count) return text.slice(0, i + 1);
  return text;
}

/** Start, end and confidence factor of the value at the beginning of the text. */
function readValue({ value: kind, category }: Entity, text: string, how: How): [number, number, number] | null {
  if (kind === "secret" || kind === "secret_strict" || kind === "key") {
    let value = secretPart(text);
    const offset = text[0] && "\"'`".includes(text[0]) ? 1 : 0;
    const compact = value.replaceAll(" ", "");
    const list = words(value);
    if (!list.length || isStop(value) || (how !== "sep" && value.endsWith("?")) || (how === "cell" && full(X.constant, value))) return null;
    const [digit, letter, symbol] = [/\d/.test(compact), /\p{L}/u.test(compact), /[^\p{L}\p{N}]/u.test(compact)];
    const inner = /\p{Ll}\p{Lu}/u.test(compact);
    if (kind === "secret") {
      if (how === "bare") {
        value = rstrip(list[0] ?? "", ".,;)");
        const mixed = digit && value.length >= 6 && /\p{L}/u.test(value) && /\d/.test(value);
        return mixed || /^\d{6,}$/.test(value) ? [offset, offset + value.length, 0.85] : null;
      }
      if (compact.length < 3 || list.length > (how === "sep" ? 4 : 1)) return null;
      if (how === "cell" && (value.endsWith(":") || (!digit && !symbol && compact.length < 5))) return null;
      return [offset, offset + value.length, digit || symbol || inner ? 1 : 0.85];
    }
    if (kind === "secret_strict") return how === "sep" && value.length >= 6 && list.length === 1 && digit && letter ? [offset, offset + value.length, 1] : null;
    if (category === "CONNECTION_STRING" && at(X.uri, value)) return how === "sep" && value.includes("@") ? [offset, offset + value.length, 1] : null;
    const broken = how === "sep" && list.length > 1 ? at(X.broken, value)?.[0] : undefined;
    if (broken && broken.replaceAll(" ", "").length >= 20 && digits(broken)) return [offset, offset + broken.length, 0.9];
    if (value.endsWith(":") && value.length > 12 && digit) value = value.slice(0, -1); // the edge of a cropped picture
    if (list.length > 2 || (list.length === 2 && !(compact.length >= 20 && digit)) || /[:?]$/.test(value)) return null;
    const good = (digit && letter && compact.length >= 6) || (symbol && compact.length >= 8) || (digit && compact.length >= 10);
    const plain = letter && !digit && !symbol && (compact.length >= 12 || (inner && compact.length >= 8));
    return good || plain ? [offset, offset + value.length, good ? 1 : 0.8] : null;
  }

  const lead = text[0] && "\"'`(".includes(text[0]) && kind !== "phone" ? 1 : 0;
  const capital = (text[0] ?? "").toUpperCase();
  if (kind === "id" && how !== "bare") text = text.replace(/^[a-z]{1,2}(?=\d{4})|^[a-z](?=[A-Z]\d{4})/, (m) => m.toUpperCase()); // a capital read small
  if (kind === "place" && how !== "bare" && capital.length === 1) text = capital + text.slice(1); // OCR often reads a lone "S" as a small letter
  const shape = SHAPES[kind];
  const m = shape ? at(shape, text, lead) : null;
  if (!m) {
    if (["cin", "rib", "iban", "bic"].includes(kind)) {
      const other = at(SHAPES.id ?? [], text, lead);
      if (other && digits(other[0]) >= 5 && bare(other[0]).length >= 6) return [lead, lead + other[0].length, 0.75];
    }
    return null;
  }
  let value = rstrip(m[0], " -,.;");
  const wanted = kind === "iban" ? ibanLength(value.slice(0, 2)) : undefined;
  if (wanted) value = firstCharacters(value, wanted);
  if (how === "bare" && kind === "card" && !luhn(value)) return null;
  const end = lead + value.length;
  const count = digits(value);
  const compact = bare(value);
  if (how === "bare" && !STRONG.has(kind)) return null;
  if (kind === "id" && !(count >= (how === "bare" ? 4 : 3) && compact.length >= 5 && compact.length <= 22)) {
    if (!(how !== "bare" && count && compact.length >= 8 && compact.length <= 12 && !value.includes(" ") && value === value.toUpperCase() && value !== value.toLowerCase())) return null;
  }
  if (kind === "ref" && !(count >= (how === "bare" ? 4 : 2) && compact.length >= 4 && compact.length <= 26)) return null;
  if (kind === "account" && (count < 2 || compact.length + value.split(/[*•]/).length - 1 < 5 || all(SHAPES.date ?? [], value).length)) return null;
  if (kind === "rib" && count < 8) return null;
  if (kind === "phone" && (count < 7 || count > 15)) return null;
  if (kind === "codes" && compact.length < 6) return null;
  if (kind === "money" && how === "bare" && !all(X.currency, value).length && count < 4) return null;
  if (["name", "given", "org", "place"].includes(kind)) {
    const list = value.split(/[\s,]+/).filter(Boolean);
    const rest = text.slice(end).trim();
    if (list.some((w) => w.length > 2 && STOP.has(fold(w.replace(/^[.,']+|[.,']+$/g, ""))))) return null;
    if (how === "cell" && rest && !"(,-/<|".includes(rest[0] ?? "")) return null;
    if (kind !== "org" && (count || value.includes("_"))) return null;
    if (kind === "org" && (value.length < 2 || !/\p{L}/u.test(value) || at(X.call, text, end))) return null;
    if (kind === "name" && /^(?:\.[\p{L}\p{N}_]|\/|@|\(\))/u.test(text.slice(end))) return null;
  }
  if (kind === "phrase" && (isStop(value) || !/\p{L}/u.test(value))) return null;
  if (kind === "address") {
    if (value.includes("@") || value.includes("://") || at(X.notAnAddress, value) || all(X.currencyWord, value).length || isStop(value)) return null;
    if (value.length < 8 || !(count || words(value).length >= 3)) return null;
  }
  return [lead, end, 1];
}

/** The cell that is left-, right- or centre-aligned with the header, or that clearly overlaps it. */
function cellUnder(head: Segment, row: Segment[]): Segment | null {
  const width = Math.max(head.x1 - head.x0, 1);
  let best: Segment | null = null;
  let bestGap = Infinity;
  for (const seg of row) {
    if (Math.min(seg.x1, head.x1) - Math.max(seg.x0, head.x0) <= 0) continue;
    const gap = Math.min(Math.abs(seg.x0 - head.x0), Math.abs(seg.x1 - head.x1), Math.abs(seg.x0 + seg.x1 - head.x0 - head.x1) / 2);
    if (gap < 0.8 * width && gap < bestGap) [best, bestGap] = [seg, gap];
  }
  return best;
}

const inkless = (s: string) => full(X.noInk, s);

const OWN: Entity = { id: "own", category: "CUSTOM_KEYWORD", title: "Information next to your label", value: "any", confidence: 0.9, bare: false, country: null, check: null };
function ownLabels(low: string, names: string[]): Label[] {
  return names.flatMap((name) => {
    const source = all(X.word, name).map((m) => fold(m[0]).replace(/[\\^$.*+?()[\]{}|/]/g, "\\$&")).join("[^\\p{L}\\p{N}]{0,3}");
    return source ? all([`(?<![\\p{L}\\p{N}])${source}(?![\\p{L}\\p{N}])`, "u"], low).map((m) => ({ start: m.index, end: m.index + m[0].length, entity: OWN, name, exact: true })) : [];
  });
}

export function fields(doc: Doc, countries: string[] = [], names: string[] = []): Span[] {
  const { text } = doc;
  const low = fold(text);
  const own = ownLabels(low, names);
  const labels = [...own, ...findLabels(text, low).filter((x) => !own.some((o) => o.start < x.end && x.start < o.end))].sort((a, b) => a.start - b.start);
  const inside = (s: Segment) => text.slice(s.start, s.end);
  const rows = doc.rows.map((row) => row.filter((s) => !inkless(inside(s)))).filter((r) => r.length > 0);
  const place = new Map(rows.flatMap((row, r) => row.map((s, i) => [s.start, [r, i] as const] as const)));
  const byCell = new Map<number, { seg: Segment; list: Label[] }>();
  const cellOf = new Map<number, Segment>();
  for (const label of labels) {
    const seg = segmentAt(doc, label.start);
    if (!seg) continue;
    cellOf.set(label.start, seg);
    const known = byCell.get(seg.start);
    if (known) known.list.push(label);
    else byCell.set(seg.start, { seg, list: [label] });
  }
  const next = new Map([...byCell.values()].flatMap(({ list }) => list.slice(1).map((b, i) => [list[i]?.start ?? -1, b] as const)));
  const tailAt = (pos: number, end = text.length) => at(X.tail, text.slice(pos, Math.min(end, pos + 160)));
  const stops = labels.filter((x) => {
    const t = tailAt(x.end);
    return t && !group(t, "words");
  }).map((x) => x.start);
  const isLabel = new Map([...byCell].map(([start, { seg, list }]) => {
    let pos = seg.start;
    for (const label of list) {
      if (!inkless(text.slice(pos, label.start))) return [start, false] as const;
      pos = label.end;
    }
    return [start, inkless(text.slice(pos, seg.end))] as const;
  }));

  const limit = (start: number, seg: Segment) => {
    let [lo, hi] = [0, stops.length];
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if ((stops[mid] ?? 0) <= start) lo = mid + 1;
      else hi = mid;
    }
    return Math.min(seg.end, stops[lo] ?? seg.end);
  };
  const make = (label: Label, start: number, end: number, factor: number, where: string): Span => {
    const { entity: e, name } = label;
    const value = text.slice(start, end);
    let confidence = e.confidence * factor;
    let kind: Span["kind"] = "context";
    let why = `${where} “${name}”`;
    const verdict = e.check ? verify(e.check, value) : null;
    if (verdict) [confidence, kind, why] = [0.98, "checksum", `${why}, and its check digits are valid`];
    else if (verdict === false) [confidence, why] = [Math.min(confidence, 0.7), `${why}, but its check digits do not match: typing or reading error, or another format`];
    else if (e.value === "cin" && factor === 1 && value.replace(/[^\p{L}\p{N}]/gu, "").length === 8) [kind, why] = ["pattern", `${why}, with the eight digits of this document`];
    return { start, end, category: e.category as Category, confidence: Math.round(confidence * 1000) / 1000, kind, source: "field_rules", explanation: `${e.title}. ${why}`, entity: e.title };
  };
  const valueAt = (label: Label, start: number, stop: number, how: How) => {
    const hit = readValue(label.entity, text.slice(start, Math.min(stop, start + F.maxValue)), how);
    return hit ? make(label, start + hit[0], start + hit[1], hit[2], "Follows the label") : null;
  };
  const bareValue = (label: Label, seg: Segment) => {
    const pos = label.end + (at(X.verb, text.slice(label.end, seg.end))?.[0].length ?? 0);
    if (pos >= seg.end || (/[\p{L}\p{N}]/u.test(text[label.end] ?? "") && !"°º ".includes(text[label.end - 1] ?? "-"))) return null;
    if (text.slice(label.end, pos + 1).replace(/^ +/, "").startsWith("-")) {
      const name = text.slice(label.start, label.end);
      // "--token $TOKEN --password": the next option. "DB_PASSWORD-x7": a misread equals sign.
      if (text[label.end] !== "-" || name !== name.toUpperCase() || name === name.toLowerCase() || !["secret", "key"].includes(label.entity.value)) return null;
      return valueAt(label, label.end + 1, limit(label.end + 1, seg), "bare");
    }
    return valueAt(label, pos, limit(pos, seg), "bare");
  };
  const cellValue = (label: Label, cell: Segment, where: string, separated = false) => {
    if (isLabel.get(cell.start)) return null;
    const body = inside(cell);
    const edge = at(["money", "phone"].includes(label.entity.value) ? X.edgeSoft : X.edge, body)?.[0].length ?? 0;
    const explicit = separated || /[:=：]/.test(body.slice(0, edge));
    const hit = readValue(label.entity, body.slice(edge), explicit ? "sep" : "cell");
    if (!hit) return null;
    if (!["phrase", "address"].includes(label.entity.value) && hit[1] - hit[0] < 0.5 * body.trim().length && !explicit) return null;
    return make(label, cell.start + edge + hit[0], cell.start + edge + hit[1], hit[2] * (explicit ? 1 : 0.95), where);
  };
  const assigns = (cell: Segment) => {
    if (at(X.assignment, inside(cell))) return true;
    const first = byCell.get(cell.start)?.list[0];
    const tail = first && first.start - cell.start <= 2 ? tailAt(first.end, cell.end) : null;
    return tail !== null && !group(tail, "words");
  };
  const beside = (label: Label, seg: Segment, row: Segment[], i: number, hanging: boolean) => {
    let first = i + (seg.rtl ? -1 : 1);
    const mark = row[first];
    if (seg.rtl && first > 0 && mark && inside(mark).trim().length === 1) first--; // a colon misread as one character, alone in its cell
    const cell = row[first];
    if (!cell) return null;
    let found = cellValue(label, cell, "Next to the label", hanging);
    if (found && NUMERIC.has(label.entity.value)) {
      let end = found.end;
      for (let j = first; end === row[j]?.end && digits(text.slice(found.start, end)) < 20; j++) {
        const more = row[j + 1];
        if (!more || !full(X.group, inside(more))) break;
        end = more.end;
      }
      if (end !== found.end) found = make(label, found.start, end, readValue(label.entity, text.slice(found.start, end), "cell")?.[2] ?? 1, "Next to the label");
    }
    if (found && WORDY.has(label.entity.value)) {
      const step = seg.rtl ? -1 : 1;
      let [from, to] = [found.start, found.end];
      for (let j = first; ; j += step) {
        const [a, b] = [row[j], row[j + step]];
        if (!a || !b || !seg.height || Math.max(a.x0, b.x0) - Math.min(a.x1, b.x1) > 1.2 * seg.height || isLabel.get(b.start)) break;
        [from, to] = [Math.min(from, b.start), Math.max(to, b.end)];
      }
      found = { ...found, start: from, end: to };
    }
    return found;
  };
  const below = (label: Label, head: Segment, r: number) => {
    const out: Span[] = [];
    let misses = 0;
    let last = head;
    let pitch = 0;
    for (const row of rows.slice(r + 1)) {
      const cell = cellUnder(head, row);
      if (cell) {
        const gap = cell.y - last.y;
        last = cell;
        if (pitch && gap > 1.35 * pitch) break;
        pitch ||= gap;
        if (isLabel.get(cell.start) || assigns(cell)) break;
        if (head.height && gap > 6 * head.height) break;
        const found = cellValue(label, cell, "Under the label");
        if (found) {
          out.push(found);
          misses = 0;
          continue;
        }
      }
      if (++misses > 1) break;
    }
    return out;
  };
  const around = (label: Label, seg: Segment, hanging: boolean): Span[] => {
    const [r, i] = place.get(seg.start) ?? [0, 0];
    const row = rows[r] ?? [];
    const side = beside(label, seg, row, i, hanging);
    const near = row[i + (seg.rtl ? -1 : 1)];
    if (!side && near && at(X.reference, inside(near).replace(/^[ :=]+/, ""))) return []; // "api_key = process.env.KEY"
    const under = below(label, seg, r);
    if (!side || !under.length) return side ? [side] : under;
    const aligned = row.filter((s) => cellUnder(s, rows[r + 1] ?? []) !== null).length;
    const table = aligned >= 2 && (row.length > 2 || (isLabel.get(row[0]?.start ?? -1) === true && i > 0) || under.length > 1);
    return table ? under : [side];
  };
  const more = (label: Label, seg: Segment, hit: Span): Span[] => {
    const kind = label.entity.value;
    const here = place.get(seg.start);
    if (!["address", "codes"].includes(kind) || !here) return [hit];
    const out = [hit];
    for (const row of rows.slice(here[0] + 1, here[0] + (kind === "address" ? 3 : 12))) {
      const cell = row.find((c) => c.x0 < seg.x1 && c.x1 > seg.x0);
      if (!cell || byCell.has(cell.start)) break;
      if (kind === "address" ? !at(X.town, inside(cell)) : !full(SHAPES.codes ?? [], inside(cell))) break;
      out.push(make(label, cell.start, cell.end, 0.95, "Under the label"));
    }
    return out;
  };

  return labels.flatMap((label): Span[] => {
    const e = label.entity;
    const seg = cellOf.get(label.start);
    if (!e.category || !seg || (e.country && countries.length && !countries.includes(e.country))) return [];
    const following = next.get(label.start);
    let tail = tailAt(label.end, seg.end);
    const between = tail ? group(tail, "words") : "";
    if (tail && between) {
      const separator = label.end + tail[0].indexOf(group(tail, "sep"), tail[0].indexOf(between) + between.length);
      const list = fold(between).replace(/^[ _-]+|[ _-]+$/g, "").split(/[ _-]+/);
      if ((following && following.start < separator) || list.some((w) => STOP.has(w) && !LINKS.has(w))) tail = null;
    }
    if (e.bare && label.exact && !(tail && !between)) {
      const hit = bareValue(label, seg);
      if (hit) return [hit];
    }
    if (e.value === "lone" && (!tail || between || label.start !== seg.start)) return [];
    const hanging = tail !== null && /^[ "'`-]*$/.test(text.slice(label.end + tail[0].length, seg.end));
    if (tail && !hanging) {
      if (!label.exact && ["name", "org", "phrase"].includes(e.value) && !/^[؀-ۿ]/.test(label.name)) return [];
      const start = label.end + tail[0].length;
      const hit = valueAt(label, start, limit(start, seg), "sep");
      if (!hit && NUMERIC.has(e.value) && seg.end - start <= 4 && !following) return around(label, seg, true); // the first digits were cut from the others
      return hit ? more(label, seg, hit) : [];
    }
    if (following && following.entity.id === e.id && isLabel.get(seg.start)) return [];
    if (label.start - seg.start > 60) return [];
    const before = text.slice(seg.start, label.start);
    let ends = hanging || (!following && inkless(text.slice(label.end, seg.end)));
    if (!ends && !following) {
      const rest = text.slice(label.end, seg.end);
      const uses = rest.slice(0, 40).split(/[^\p{L}\p{N}]+/u).filter(Boolean).map(fold);
      ends = (seg.rtl === true && /^\s{1,3}\S\s*$/.test(rest)) ||
        (NUMERIC.has(e.value) && full(X.owner, rest) && !uses.some((w) => STOP.has(w))) ||
        (e.value === "secret" && rest.length <= 40 && uses.length > 0 && uses.length <= 4 && /^[ _-]/.test(rest) && !LINKS.has(uses.at(-1) ?? "") && uses.every((w) => USES.has(w)));
    }
    const lead = all(X.word, before).map((w) => fold(w[0]));
    if (!ends || lead.length > (hanging ? 3 : 2) || lead.some((w) => STOP.has(w) && !LINKS.has(w)) || /[:=.]$/.test(before.trimEnd())) return [];
    if (lead.length && !hanging && ["name", "org", "phrase", "address", "secret"].includes(e.value) && !lead.every((w) => LINKS.has(w))) return [];
    return around(label, seg, hanging);
  });
}
