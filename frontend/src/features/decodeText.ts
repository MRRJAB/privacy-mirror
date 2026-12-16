/** Read a text file as UTF-8, or as UTF-16 when it says so. Anything else is refused: unreadable text would pass every check. */
export function decodeText(data: ArrayBuffer): string {
  const [a, b] = new Uint8Array(data, 0, Math.min(2, data.byteLength));
  const encoding = a === 0xff && b === 0xfe ? "utf-16le" : a === 0xfe && b === 0xff ? "utf-16be" : "utf-8";
  let text: string;
  try {
    text = new TextDecoder(encoding, { fatal: true }).decode(data);
  } catch {
    throw new Error("This file is not UTF-8 or UTF-16 text. Save it again as UTF-8, or paste its content.");
  }
  if (text.includes("\0")) throw new Error("This file contains binary data. Import a plain text file or paste its content.");
  return text;
}
