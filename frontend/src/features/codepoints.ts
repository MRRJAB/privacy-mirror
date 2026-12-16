/** The backend counts Unicode code points, JavaScript counts UTF-16 units: split the text the way the backend does. */
export interface Piece<T> {
  text: string;
  item: T | null;
}

export function splitByRanges<T extends { start: number; end: number }>(text: string, items: T[]): Piece<T>[] {
  const chars = Array.from(text);
  const out: Piece<T>[] = [];
  let at = 0;
  for (const item of [...items].sort((a, b) => a.start - b.start)) {
    if (item.start < at) continue;
    if (item.start > at) out.push({ text: chars.slice(at, item.start).join(""), item: null });
    out.push({ text: chars.slice(item.start, item.end).join(""), item });
    at = item.end;
  }
  if (at < chars.length) out.push({ text: chars.slice(at).join(""), item: null });
  return out;
}
