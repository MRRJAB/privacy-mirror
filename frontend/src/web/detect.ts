/**
 * Detection rules of the browser edition. The patterns come from the Python engine (rules.json, written by
 * scripts/export_web_rules.py); the logic below follows backend/app/detectors. tests/unit/web.test.ts compares both.
 */
import type { Category, Policy, RiskScore, Schemas, Severity } from "../types";
import { segmentAt, type Doc } from "./document";
import { fields } from "./fields";
import rules from "./rules.json";
import { all, at, full, group, type Rx } from "./rx";
import { germanPension, ibanLength, ibanOk, luhn, nirOk, ribOk } from "./validators";

type Kind = Schemas["ConfidenceKind"];
type Context = Schemas["DocumentContext"];
export interface Span { start: number; end: number; category: Category; confidence: number; kind: Kind; source: string; explanation: string; entity?: string }
export interface Judged extends Span { severity: Severity }
type Token = [Category, Rx, number, string];

const digits = (s: string) => s.replace(/\D/g, "");
const trimEnd = (s: string, chars: string) => {
  let end = s.length;
  while (end && chars.includes(s[end - 1] ?? "")) end--;
  return s.slice(0, end);
};
const span = (start: number, end: number, category: Category, confidence: number, kind: Kind, source: string, explanation: string): Span =>
  ({ start, end, category, confidence, kind, source, explanation });

// --- credentials ----------------------------------------------------------------------------------------------------
const S = rules.secrets;
const SECRET = "secret_rules";

function entropy(v: string): number {
  const counts = new Map<string, number>();
  for (const c of v) counts.set(c, (counts.get(c) ?? 0) + 1);
  return -[...counts.values()].reduce((sum, n) => sum + (n / v.length) * Math.log2(n / v.length), 0);
}
const looksRandom = (v: string) =>
  /\p{Ll}/u.test(v) && /\p{Lu}/u.test(v) && digits(v).length >= 3 && v.split("/").length <= 3 && entropy(v) > 3.9;
const notAValue = (v: string) => at(S.notAValue, v) !== null;
const mixed = (v: string) => /\d/.test(v) && /\p{Ll}/u.test(v) && /\p{Lu}|[^\p{L}\p{N}]/u.test(v) && !notAValue(v);

function privateKeys(d: Doc): Span[] {
  const closings = all(S.pemEnd, d.text).map((m) => m.index + m[0].length);
  const out: Span[] = [];
  let covered = 0;
  for (const m of all(S.pemBegin, d.text)) {
    if (m.index < covered) continue;
    const from = m.index + m[0].length;
    let end = closings.find((c) => c > from);
    if (end === undefined) { // cropped screenshot: follow the base64 lines
      end = from;
      for (const line of d.text.slice(from).matchAll(/[^\n]+/g)) {
        const body = line[0].trim();
        if (body && !(full(S.blobLine, body.replaceAll(" ", "")) && /[\d+/=]/.test(body))) break;
        end = from + line.index + line[0].length;
      }
    }
    covered = end;
    out.push(span(m.index, end, "PRIVATE_KEY", 0.99, "pattern", SECRET, "Private key block"));
  }
  return out;
}

function passwordsInSentences(d: Doc): Span[] {
  const out: Span[] = [];
  const why = "Password written in a sentence";
  for (const m of all(S.spoken, d.text)) {
    const value = trimEnd(group(m, "v"), ".,;)");
    const start = m.index + m[0].length - group(m, "v").length;
    if (mixed(value)) out.push(span(start, start + value.length, "PASSWORD", 0.8, "context", SECRET, why));
  }
  for (const seg of d.segments) {
    if (all(S.hanging, d.text.slice(seg.start, seg.end)).length === 0) continue;
    for (const below of d.rows[seg.row + 1] ?? []) {
      const value = d.text.slice(below.start, below.end).trim();
      if (Math.abs(below.x0 - seg.x0) < seg.x1 - seg.x0 && value.length >= 6 && !/[\s=]/.test(value) && mixed(value))
        out.push(span(below.start, below.end, "PASSWORD", 0.8, "context", SECRET, why));
    }
  }
  return out;
}

const WRAPPABLE = new Set<Category>(["ACCESS_TOKEN", "API_KEY", "JWT", "CONNECTION_STRING", "SECRET_URL"]);
/** A long value that reaches the right edge goes on at the next line of the same block. */
function followWrap(d: Doc, s: Span, starts: Set<number>): Span {
  let end = s.end;
  const edge = Math.max(0, ...d.segments.map((x) => x.x1));
  for (;;) {
    const seg = segmentAt(d, end - 1);
    if (!seg || end < seg.end) break;
    const width = seg.x1 - seg.x0;
    const below = (d.rows[seg.row + 1] ?? []).find((b) => Math.abs(b.x0 - seg.x0) < width);
    if (!below || starts.has(below.start) || below.x1 - below.x0 > 1.05 * width) break;
    const body = d.text.slice(below.start, below.end);
    const rest = at(S.rest, body);
    if (rest && seg.x1 >= 0.92 * edge && below.x1 - below.x0 < 0.6 * width && rest[0].length > 1) {
      end = below.start + rest[0].length;
      break;
    }
    if (!full(S.blobLine, body) || !/\d/.test(body) || trimEnd(body, "=").includes("=")) break;
    end = below.end;
  }
  return { ...s, end };
}

function privateAddress(ip: string): boolean {
  const parts = ip.split(".");
  if (parts.some((p) => Number(p) > 255 || (p.length > 1 && p.startsWith("0")))) return false;
  const [a = 0, b = 0] = parts.map(Number);
  return a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 169 && b === 254);
}

export function secrets(d: Doc): Span[] {
  const out = privateKeys(d);
  for (const [category, rx, conf, why] of S.tokens as Token[])
    for (const m of all(rx, d.text)) out.push(span(m.index, m.index + m[0].length, category, conf, "pattern", SECRET, why));
  for (const [category, rx, why] of S.commands as [Category, Rx, string][])
    for (const m of all(rx, d.text)) {
      const value = group(m, "v");
      const start = m.index + m[0].lastIndexOf(value);
      if (!notAValue(value) && !/^[\d.]+(?::\d+){1,2}(?:\/\w+)?$/.test(value))
        out.push(span(start, start + value.length, category, 0.9, "context", SECRET, why));
    }
  out.push(...passwordsInSentences(d));
  for (const m of all(S.generic, d.text))
    if (looksRandom(m[0]) && !at(S.integrity, m[0]))
      out.push(span(m.index, m.index + m[0].length, "API_KEY", 0.6, "pattern", SECRET, "Long random-looking string, possibly a credential"));
  for (const m of all(S.ipv4, d.text))
    if (privateAddress(m[0]) && all(S.version, d.text.slice(Math.max(0, m.index - 12), m.index)).length === 0)
      out.push(span(m.index, m.index + m[0].length, "INTERNAL_HOST", 0.9, "pattern", SECRET, "Private network IP address"));
  for (const m of all(S.internalHost, d.text)) out.push(span(m.index, m.index + m[0].length, "INTERNAL_HOST", 0.85, "pattern", SECRET, "Internal host name"));
  const starts = new Set(out.map((s) => s.start));
  return out.map((s) => (WRAPPABLE.has(s.category) ? followWrap(d, s, starts) : s));
}

// --- personal and financial data ------------------------------------------------------------------------------------
const P = rules.pii;
const PII = "pii_rules";
const toDigits = (s: string) => s.replaceAll("O", "0").replaceAll("I", "1");

function ibans(d: Doc): Span[] {
  const out: Span[] = [];
  for (const m of all(P.iban, d.text)) {
    const raw = m[0];
    const wanted = ibanLength(raw.slice(0, 2));
    if (!wanted) continue;
    let count = 0;
    let end = raw.length;
    for (let i = 0; i < raw.length; i++) {
      if (raw[i] !== " ") count++;
      if (count === wanted) {
        end = i + 1;
        break;
      }
    }
    if (count < wanted - 3) continue;
    const value = raw.slice(0, end);
    const country = value.slice(0, 2);
    const valid = [value, country + toDigits(value.slice(2, 4)) + value.slice(4), country + toDigits(value.slice(2))].some(ibanOk);
    if (valid) out.push(span(m.index, m.index + end, "IBAN", 0.99, "checksum", PII, "IBAN with a valid mod-97 checksum"));
    else if (digits(value).length >= 10)
      out.push(span(m.index, m.index + end, "IBAN", 0.7, "pattern", PII, "IBAN format, but the checksum does not match (typo, fake or OCR error)"));
  }
  return out;
}

export function personal(d: Doc): Span[] {
  const accounts = ibans(d);
  const out = [...accounts];
  const add = (rx: Rx, category: Category, conf: number, kind: Kind, why: string, keep: (value: string, start: number) => boolean = () => true) => {
    for (const m of all(rx, d.text)) if (keep(m[0], m.index)) out.push(span(m.index, m.index + m[0].length, category, conf, kind, PII, why));
  };
  add(P.email, "EMAIL", 0.95, "pattern", "E-mail address");
  add(P.email_cut, "EMAIL", 0.6, "pattern", "E-mail address cut at the edge of the picture");
  add(P.card, "CREDIT_CARD", 0.97, "checksum", "Payment card number with a valid Luhn checksum", (v, start) =>
    !accounts.some((s) => s.start <= start && start + v.length <= s.end) && luhn(v) && "23456".includes(v[0] ?? ""));
  add(P.phone, "PHONE", 0.85, "pattern", "Phone number format", (v) => digits(v).length >= 8 && digits(v).length <= 15);
  add(P.us_ssn, "ID_NUMBER", 0.8, "pattern", "US social security number format");
  add(P.nir, "ID_NUMBER", 0.98, "checksum", "French social security number with a valid key", nirOk);
  add(P.plate_fr, "LICENSE_PLATE", 0.75, "pattern", "Vehicle registration format");
  for (const rx of [P.address_en, P.address_fr, P.address_de]) add(rx, "ADDRESS", 0.8, "pattern", "Postal address format");
  add(P.mf_tn, "ID_NUMBER", 0.85, "pattern", "Tunisian tax number format");
  add(P.rib_tn, "BANK_ACCOUNT", 0.9, "checksum", "Twenty digits with the valid key of a Tunisian RIB", (v) => ribOk(v) === true);
  add(P.rvnr_de, "ID_NUMBER", 0.9, "checksum", "German pension insurance number with a valid check digit", germanPension);
  return out;
}

// --- names ----------------------------------------------------------------------------------------------------------
const FIRST = new Set(rules.names.first);
const UI = new Set(rules.names.ui);
const plausible = (name: string) => {
  const words = name.split(/[\s-]+/).filter(Boolean);
  if (words.length < 2 || words.length > 5 || /[\d@/_=<>{}()[\]#:;|\\]/.test(name)) return false;
  return words.every((w) => w[0] === w[0]?.toUpperCase() || w.length <= 3) && !words.some((w) => UI.has(w.toLowerCase().replace(/^[.,']+|[.,']+$/g, "")));
};

/** The language model of the desktop edition is not here: a first-name list, titles and greetings only. */
export function names(d: Doc): Span[] {
  const out: Span[] = [];
  const add = (start: number, text: string, conf: number, kind: Kind, why: string) =>
    out.push(span(start, start + text.length, "PERSON_NAME", conf, kind, "name_rules", why));
  for (const m of all(rules.names.full, d.text))
    if (FIRST.has(group(m, "first").toLowerCase().split("-")[0] ?? "") && !UI.has(group(m, "last").toLowerCase()))
      add(m.index, m[0], 0.8, "pattern", "Common first name followed by a surname");
  for (const m of all(rules.names.titled, d.text)) add(m.index, m[0], 0.85, "pattern", "Name after a title");
  for (const m of all(rules.names.greeting, d.text)) {
    const name = group(m, "name");
    if (plausible(name)) add(m.index + m[0].length - name.length, name, 0.75, "context", "Name after a greeting");
  }
  for (const m of all(rules.names.mailbox, d.text)) if (plausible(group(m, "name"))) add(m.index, group(m, "name"), 0.85, "context", "Name in front of an e-mail address");
  return out;
}

// --- context --------------------------------------------------------------------------------------------------------
const X = rules.context;
const CONTEXT = "context_rules";
export function context(d: Doc): Span[] {
  const out: Span[] = [];
  for (const m of all(X.marking, d.text))
    out.push(span(m.index, m.index + m[0].length, "CONFIDENTIAL_MARKING", 0.9, "pattern", CONTEXT, "The document carries a confidentiality marking"));
  return out;
}

// --- fusion, severity, score ----------------------------------------------------------------------------------------
const RANK: Record<Severity, number> = { INFO: 0, LOW: 1, MEDIUM: 2, HIGH: 3, CRITICAL: 4 };
const SEVERITY = rules.severity as Record<Category, Severity>;
const KIND: Record<string, number> = { user: 5, checksum: 4, pattern: 3, context: 2, model: 1 };
const priority = (s: Span) => [Number(s.confidence >= 0.65), RANK[SEVERITY[s.category]], KIND[s.kind] ?? 0, s.confidence, s.end - s.start];
const stronger = (a: Span, b: Span) => {
  const [pa, pb] = [priority(a), priority(b)];
  const i = pa.findIndex((v, n) => v !== pb[n]);
  return i >= 0 && (pb[i] ?? 0) > (pa[i] ?? 0) ? b : a;
};

/** Union of overlapping findings, described by the strongest one. The covered characters never decrease. */
export function merge(spans: Span[]): Span[] {
  const out: Span[] = [];
  for (const s of spans.filter((x) => x.end > x.start).sort((a, b) => a.start - b.start || b.end - a.end)) {
    const last = out.at(-1);
    if (last && s.start < last.end) {
      const best = stronger(last, s);
      out[out.length - 1] = {
        ...best, start: last.start, end: Math.max(last.end, s.end),
        confidence: last.category === s.category ? Math.max(last.confidence, s.confidence) : best.confidence,
      };
    } else out.push(s);
  }
  return out;
}

const PROPAGATE = new Set<Category>(["PERSON_NAME", "CLIENT_NAME", "PASSWORD", "API_KEY", "ACCESS_TOKEN", "PROJECT_NAME", "ID_NUMBER", "SESSION_ID", "BANK_ACCOUNT"]);
/** A value recognised once is sensitive everywhere in the document, even without its label. */
function propagate(d: Doc, spans: Span[]): Span[] {
  const values = new Map<string, Span>();
  for (const s of spans) {
    const v = d.text.slice(s.start, s.end).trim();
    if (PROPAGATE.has(s.category) && v.length >= 6 && /[ \d]/.test(v) && !values.has(v)) values.set(v, s);
  }
  const word = (c: string | undefined) => c !== undefined && /[\p{L}\p{N}_]/u.test(c);
  const out: Span[] = [];
  for (const [v, origin] of values)
    for (let i = d.text.indexOf(v); i >= 0; i = d.text.indexOf(v, i + v.length)) {
      const end = i + v.length;
      if (!word(d.text[i - 1]) && !word(d.text[end]) && !spans.some((s) => s.start <= i && end <= s.end))
        out.push({ ...origin, start: i, end, source: "propagation", explanation: `Same value as another finding (${origin.explanation.toLowerCase()})` });
    }
  return out;
}

const CREDENTIAL = new Set<Category>(["PASSWORD", "API_KEY", "ACCESS_TOKEN", "JWT", "CONNECTION_STRING", "SECRET_URL", "SESSION_ID"]);
/**
 * Tesseract misreads some characters of a long key, or cuts it in two. The mask goes on to the end of the word, then
 * over the next words of the cell that look like the rest of the key.
 */
function complete(d: Doc, s: Span): Span {
  const seg = segmentAt(d, s.end - 1);
  if (!seg || !CREDENTIAL.has(s.category)) return s;
  const rest = /^\S*(?: (?!https?:)(?=\S*\d)(?=\S*\p{L})\S{8,})*/u.exec(d.text.slice(s.end, seg.end))?.[0] ?? "";
  return { ...s, end: s.end + rest.length };
}

/** Words, labels and identifiers that the user adds for one analysis. */
export const extended = (p: Policy, o: Schemas["DetectionOptions"]): Policy => ({
  ...p, countries: o.countries?.length ? o.countries : (p.countries ?? []), keywords: [...(p.keywords ?? []), ...(o.keywords ?? [])],
  labels: [...(p.labels ?? []), ...(o.labels ?? [])], identifiers: [...(p.identifiers ?? []), ...(o.identifiers ?? [])],
});
const escaped = (s: string) => s.replace(/[\\^$.*+?()[\]{}|/-]/g, "\\$&");
const MASK: Record<string, string> = { "#": "\\d", "@": "\\p{L}", "*": "[\\p{L}\\p{N}]", " ": "[ \\-]?", "-": "[ \\-]?" };
function ownRules(d: Doc, p: Policy): Span[] {
  const find = (source: string, category: Category, why: string, entity = "") =>
    [...d.text.matchAll(new RegExp(source, "giu"))].map((m) => ({ ...span(m.index, m.index + m[0].length, category, 1, "user", "policy", why), entity }));
  return [
    ...(p.keywords ?? []).flatMap((w) => find(`(?<![\\p{L}\\p{N}_])${escaped(w)}(?![\\p{L}\\p{N}_])`, "CUSTOM_KEYWORD", "Keyword listed in the active policy")),
    ...(p.identifiers ?? []).flatMap((m) =>
      find(`(?<![\\p{L}\\p{N}])${[...m].map((c) => MASK[c] ?? escaped(c)).join("")}(?![\\p{L}\\p{N}])`, "REFERENCE", "Identifier of your organisation", "Your identifier")),
  ];
}

export const POLICIES = rules.policies as unknown as Policy[];
const PERSONAL = new Set<Category>(["PERSON_NAME", "EMAIL", "PHONE", "ADDRESS", "DATE_OF_BIRTH", "ID_NUMBER"]);

export function classify(d: Doc): Context {
  const hits = Object.entries(X.domains).map(([name, rx]) => [name, new Set(all(rx, d.shadow).map((m) => m[0].toLowerCase())).size] as const);
  const best = hits.reduce((a, b) => (b[1] > a[1] ? b : a));
  return { domain: (best[1] >= 2 ? best[0] : "general") as Context["domain"], marked_confidential: all(X.marking, d.text).length > 0 };
}

export function detect(d: Doc, policy: Policy): { found: Judged[]; context: Context } {
  const first = merge(merge([...personal(d), ...secrets(d), ...names(d), ...fields(d, policy.countries, policy.labels), ...context(d), ...ownRules(d, policy)]).map((s) => complete(d, s)));
  const about = classify(d);
  const found = merge([...first, ...propagate(d, first)]).map((s): Judged => {
    const severity = policy.severities?.[s.category] ?? SEVERITY[s.category];
    if (s.category === "EMAIL" && at(X.roleAccount, d.text.slice(s.start, s.end).replaceAll(" ", "")))
      return { ...s, severity: "LOW", explanation: `${s.explanation} - generic role mailbox, probably public` };
    if (PERSONAL.has(s.category) && RANK[severity] < RANK.HIGH) {
      if (about.domain === "hr" || about.domain === "healthcare")
        return { ...s, severity: "HIGH", explanation: `${s.explanation} - personal data in a document that looks like ${about.domain} material` };
      if (about.marked_confidential) return { ...s, severity: "HIGH", explanation: `${s.explanation} - personal data in a document marked confidential` };
    }
    return { ...s, severity };
  });
  return { found, context: about };
}

export const actionFor = (s: Severity): Schemas["Action"] => (RANK[s] >= RANK.MEDIUM ? "REDACT" : s === "LOW" ? "REVIEW" : "NONE");

const LIMITS = rules.limits as unknown as Record<string, [number, string]>;
/** Same formula as backend/app/engines/risk/score.py. */
export function score(items: { severity: Severity; confidence: number }[], limits: string[] = []): RiskScore {
  const weight = rules.weight as Record<Severity, number>;
  const exposure = 100 * (1 - items.reduce((clear, i) => clear * (1 - weight[i.severity] * (0.6 + 0.4 * i.confidence)), 1));
  const known = limits.flatMap((l) => (l in LIMITS ? [LIMITS[l] as [number, string]] : []));
  const penalty = known.reduce((sum, [points]) => sum + points, 0);
  const value = Math.min(100, exposure > 0 ? Math.max(1, Math.round(exposure + penalty)) : penalty);
  const critical = items.filter((i) => i.severity === "CRITICAL").length;
  const level: Severity = critical || value >= 70 ? "CRITICAL" : value >= 40 ? "HIGH" : value >= 15 ? "MEDIUM" : value >= 1 ? "LOW" : "INFO";
  return { score: value, level, remaining: items.length, critical, coverage_penalty: penalty, notes: known.map(([, note]) => note) };
}
