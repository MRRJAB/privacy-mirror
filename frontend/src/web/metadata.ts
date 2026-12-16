/** Names the hidden blocks of a picture file. Their content is neither read nor shown. */
import type { Schemas } from "../types";

type Item = Schemas["MetadataItem"];
const PNG: Record<string, Item["category"]> = { eXIf: "EXIF", tEXt: "COMMENT", zTXt: "COMMENT", iTXt: "XMP", tIME: "DATES" };

const ascii = (b: Uint8Array, at: number, n: number) => String.fromCharCode(...b.subarray(at, at + n));

/** Decides from the bytes: a file name or a declared type proves nothing. */
export function typeOf(b: Uint8Array): string | null {
  if (b[0] === 0x89 && ascii(b, 1, 3) === "PNG") return "image/png";
  if (b[0] === 0xff && b[1] === 0xd8) return "image/jpeg";
  return ascii(b, 0, 4) === "RIFF" && ascii(b, 8, 4) === "WEBP" ? "image/webp" : null;
}

export function hiddenData(b: Uint8Array, type: string): Item[] {
  const found = new Map<Item["category"], Set<string>>();
  const add = (category: Item["category"], field: string) => found.set(category, (found.get(category) ?? new Set()).add(field));
  const view = new DataView(b.buffer, b.byteOffset, b.byteLength);
  if (type === "image/png") {
    for (let at = 8; at + 8 <= b.length; at += 12 + view.getUint32(at)) {
      const name = ascii(b, at + 4, 4);
      const category = PNG[name];
      if (category) add(category, `${name} block`);
    }
  } else if (type === "image/jpeg") {
    for (let at = 2; at + 4 <= b.length && b[at] === 0xff && b[at + 1] !== 0xda; at += 2 + view.getUint16(at + 2)) {
      const marker = b[at + 1];
      if (marker === 0xe1) add(ascii(b, at + 4, 4) === "Exif" ? "EXIF" : "XMP", "APP1 block");
      else if (marker === 0xed) add("IPTC", "APP13 block");
      else if (marker === 0xfe) add("COMMENT", "comment block");
    }
  } else {
    for (let at = 12; at + 8 <= b.length;) {
      const name = ascii(b, at, 4);
      if (name === "EXIF") add("EXIF", "EXIF block");
      if (name === "XMP ") add("XMP", "XMP block");
      const size = view.getUint32(at + 4, true);
      at += 8 + size + (size % 2);
    }
  }
  return [...found].map(([category, fields]) => ({ category, severity: "LOW", fields: [...fields] }));
}
