/** Regular expressions exported by scripts/export_web_rules.py: [source, flags]. Compiled once. */
export type Rx = string[];
const cache = new Map<string, RegExp>();

export function compile(rx: Rx, extra: "g" | "y" | "full"): RegExp {
  const [source = "", flags = "u"] = rx;
  const key = `${extra}/${flags}/${source}`;
  let found = cache.get(key);
  if (!found) {
    found = extra === "full" ? new RegExp(`^(?:${source})$`, flags) : new RegExp(source, flags + extra);
    cache.set(key, found);
  }
  return found;
}
export const all = (rx: Rx, text: string) => [...text.matchAll(compile(rx, "g"))];
export const at = (rx: Rx, text: string, pos = 0) => {
  const r = compile(rx, "y");
  r.lastIndex = pos;
  return r.exec(text);
};
export const full = (rx: Rx, text: string) => compile(rx, "full").test(text);
export const group = (m: RegExpMatchArray, name: string) => m.groups?.[name] ?? "";
