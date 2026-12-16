import { beforeEach, describe, expect, it, vi } from "vitest";

const NONE = { script: "auto" as const, countries: [], keywords: [], labels: [], identifiers: [] };

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const stream = (...chunks: string[]) =>
  new Response(new ReadableStream({ start(c) { chunks.forEach((x) => c.enqueue(new TextEncoder().encode(x))); c.close(); } }));

describe("API client", () => {
  const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
  beforeEach(() => {
    vi.resetModules();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });
  const load = async () => (await import("../../src/services/api")).api;

  it("gets a new token once when the backend restarted", async () => {
    fetchMock.mockResolvedValueOnce(json({ token: "old" })).mockResolvedValueOnce(json({ code: "forbidden", message: "no" }, 403))
      .mockResolvedValueOnce(json({ token: "new" })).mockResolvedValueOnce(json([]));
    expect(await (await load()).policies()).toEqual([]);
    expect(new Headers(fetchMock.mock.calls[3]?.[1]?.headers).get("X-PM-Token")).toBe("new");
  });
  it("says that the engine is offline when the request cannot leave", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed"));
    await expect((await load()).policies()).rejects.toMatchObject({ code: "offline" });
  });
  it("never sends the original file name", async () => {
    fetchMock.mockResolvedValueOnce(json({ token: "t" })).mockResolvedValueOnce(json({ text: "" }));
    await (await load()).extractText(new File(["x"], "salary-of-sarah.png"));
    expect((((fetchMock.mock.calls[1]?.[1]?.body as FormData).get("file")) as File).name).toBe("image");
  });
  it("reads events split across chunks", async () => {
    fetchMock.mockResolvedValueOnce(json({ token: "t" })).mockResolvedValueOnce(stream('{"type":"stage","sta', 'ge":"ocr","status":"running"}\n{"type":"result","result":{}}\n'));
    const seen: string[] = [];
    await (await load()).analyzeImage(new Blob(["x"]), "default", "fast", NONE, (e) => seen.push(e.type), new AbortController().signal);
    expect(seen).toEqual(["stage", "result"]);
  });
  it("fails when the stream ends without a result, instead of looking clean", async () => {
    fetchMock.mockResolvedValueOnce(json({ token: "t" })).mockResolvedValueOnce(stream('{"type":"stage","stage":"ocr","status":"running"}\n'));
    await expect((await load()).analyzeImage(new Blob(["x"]), "default", "fast", NONE, () => undefined, new AbortController().signal)).rejects.toMatchObject({ code: "interrupted" });
  });
});
