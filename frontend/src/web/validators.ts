/** Check digits. Same functions as backend/app/detectors/pii/validators.py. */
import rules from "./rules.json";

const digits = (s: string) => s.replace(/\D/g, "");
const IBAN_LENGTHS = rules.pii.ibanLengths as Record<string, number>;
const COUNTRIES = new Set(rules.fields.countries);
export const ibanLength = (country: string) => IBAN_LENGTHS[country];

export function luhn(number: string): boolean {
  const d = digits(number);
  if (d.length < 12 || d.length > 19 || new Set(d).size === 1) return false;
  const total = [...d].reverse().reduce((sum, c, i) => {
    const n = Number(c);
    return sum + (i % 2 ? (n > 4 ? n * 2 - 9 : n * 2) : n);
  }, 0);
  return total % 10 === 0;
}

export function ibanOk(value: string): boolean {
  const iban = value.replace(/\s/g, "").toUpperCase();
  if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(iban)) return false;
  const expected = IBAN_LENGTHS[iban.slice(0, 2)];
  if (expected && iban.length !== expected) return false;
  const number = [...iban.slice(4), ...iban.slice(0, 4)].map((c) => parseInt(c, 36)).join("");
  return Number(BigInt(number) % 97n) === 1;
}

export function nirOk(value: string): boolean {
  const n = value.toUpperCase().replace(/[^0-9AB]/g, "").replace(/^(\d{5})2([AB])/, (_, a: string, b: string) => a + (b === "A" ? "19" : "18"));
  return /^\d{15}$/.test(n) && 97 - Number(BigInt(n.slice(0, 13)) % 97n) === Number(n.slice(13));
}

/** Null when the value has another length. */
export function ribOk(value: string): boolean | null {
  const v = value.toUpperCase().replace(/[^0-9A-Z]/g, "");
  if (/^\d{20}$/.test(v)) return BigInt(v) % 97n === 0n;
  if (!/^\d{10}[0-9A-Z]{11}\d{2}$/.test(v)) return null;
  const account = v.slice(10, 21).replace(/[A-Z]/g, (c) => "12345678912345678923456789"[c.charCodeAt(0) - 65] ?? "0");
  return 97 - Number((89n * BigInt(v.slice(0, 5)) + 15n * BigInt(v.slice(5, 10)) + 3n * BigInt(account)) % 97n) === Number(v.slice(21));
}

const frenchTax = (d: string) => /^[0-3]\d{12}$/.test(d) && Number(d.slice(0, 10)) % 511 === Number(d.slice(10));

export function germanTax(d: string): boolean {
  if (!/^[1-9]\d{10}$/.test(d)) return false;
  const counts = new Map<string, number>();
  for (const c of d.slice(0, 10)) counts.set(c, (counts.get(c) ?? 0) + 1);
  const repeated = [...counts.values()].filter((n) => n > 1);
  if (repeated.length !== 1 || (repeated[0] ?? 0) > 3) return false;
  let product = 10;
  for (const c of d.slice(0, 10)) product = (((Number(c) + product) % 10 || 10) * 2) % 11;
  return (11 - product) % 10 === Number(d[10]);
}

export function germanPension(value: string): boolean {
  const m = /^(\d{2}(\d{2})(\d{2})\d{2})([A-Z])(\d{2})(\d)$/.exec(value.toUpperCase().replace(/[^\p{L}\p{N}_]/gu, ""));
  if (!m || Number(m[3]) < 1 || Number(m[3]) > 12 || Number(m[2]) === 0) return false;
  const number = `${m[1] ?? ""}${String((m[4] ?? "").charCodeAt(0) - 64).padStart(2, "0")}${m[5] ?? ""}`;
  const total = [2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1].reduce((sum, f, i) => {
    const product = Number(number[i]) * f;
    return sum + Math.floor(product / 10) + (product % 10);
  }, 0);
  return total % 10 === Number(m[6]);
}

const bicOk = (value: string) => {
  const v = value.replaceAll(" ", "");
  return /^[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?$/.test(v) && COUNTRIES.has(v.slice(4, 6));
};

/** Check digits of a labelled value. Null when the value has no known check digit: that is not an error. */
export function verify(name: string, value: string): boolean | null {
  const compact = value.replace(/[^0-9A-Za-z]/g, "").toUpperCase();
  const number = /^\d+$/.test(compact) ? compact : "";
  if (name === "rib") return ribOk(value);
  if (name === "iban") return /^[A-Z]{2}\d{2}/.test(compact) ? ibanOk(value) : ribOk(value);
  if (name === "card") return number.length >= 12 && number.length <= 19 ? luhn(number) : null;
  if (name === "bic") return bicOk(value) ? null : false;
  if (name === "social") {
    if (/^[12]\d{4}(?:\d{2}|2[AB])\d{8}$/.test(compact)) return nirOk(value);
    return /^\d{8}[A-Z]\d{3}$/.test(compact) ? germanPension(value) : null;
  }
  return number.length === 13 ? frenchTax(number) : number.length === 11 ? germanTax(number) : null;
}
