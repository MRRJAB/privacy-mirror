/** Small helpers shared by the desktop and the browser editions. */
export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
