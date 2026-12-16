import type {
  AnalysisEvent, BenchmarkResults, Capabilities, ImageRedactionRequest, Job, Mode, Policy, RiskScore, Schemas, Setup,
  StatsSummary, TextAnalysis, TextRedaction, VerificationReport, VerificationRequest,
} from "../types";

export { download, message } from "./files";

const BASE = "/api/v1";

export class ApiError extends Error {
  readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
  }
}

const offline = () => new ApiError("offline", "The local engine is not reachable. Start Privacy Mirror again, then retry.");

async function toError(r: Response): Promise<ApiError> {
  const body = (await r.json().catch(() => null)) as { code?: string; message?: string } | null;
  // Without a JSON body the answer came from the development proxy, not from the backend.
  return body?.message ? new ApiError(body.code ?? "error", body.message) : offline();
}

let token: Promise<string> | null = null;

/** The session token proves that a request comes from this page and not from another website. */
export function sessionToken(): Promise<string> {
  token ??= fetch(`${BASE}/session`)
    .then(async (r) => {
      if (!r.ok) throw await toError(r);
      return ((await r.json()) as { token: string }).token;
    })
    .catch((e: unknown) => {
      token = null;
      throw e instanceof ApiError ? e : offline();
    });
  return token;
}

async function request(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("X-PM-Token", await sessionToken());
  let response: Response;
  try {
    response = await fetch(BASE + path, { ...init, headers });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw offline();
  }
  if (response.status === 403 && retry) {
    token = null; // the backend restarted and drew a new token
    return request(path, init, false);
  }
  if (!response.ok) throw await toError(response);
  return response;
}

const json = async <T>(path: string, init?: RequestInit) => (await (await request(path, init)).json()) as T;
const post = <T>(path: string, body: unknown, signal?: AbortSignal) =>
  json<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: signal ?? null });

function form(file: Blob, fields: Record<string, string>): FormData {
  const data = new FormData();
  data.append("file", file, "image"); // the original file name is never sent
  for (const [k, v] of Object.entries(fields)) data.append(k, v);
  return data;
}

export const api = {
  capabilities: () => json<Capabilities>("/capabilities"),

  async analyzeImage(file: Blob, policy: string, mode: Mode, options: Schemas["DetectionOptions"], onEvent: (e: AnalysisEvent) => void, signal: AbortSignal) {
    const response = await request("/images/analyze/stream", { method: "POST", body: form(file, { policy_id: policy, mode, options: JSON.stringify(options) }), signal });
    if (!response.body) throw offline();
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished = false;
    for (;;) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        const event = JSON.parse(line) as AnalysisEvent;
        if (event.type === "error") throw new ApiError(event.code, event.message);
        finished ||= event.type === "result";
        onEvent(event);
      }
      if (done) break;
    }
    if (!finished) throw new ApiError("interrupted", "The analysis stopped before it was complete. Nothing was verified.");
  },
  redactImage: async (file: Blob, options: ImageRedactionRequest) =>
    (await request("/images/redact", { method: "POST", body: form(file, { options: JSON.stringify(options) }) })).blob(),
  verifyImage: (file: Blob, options: VerificationRequest) =>
    json<VerificationReport>("/images/verify", { method: "POST", body: form(file, { options: JSON.stringify(options) }) }),
  extractText: (file: Blob, script: Schemas["DetectionOptions"]["script"] = "auto") => json<Schemas["ExtractedText"]>("/images/extract-text", { method: "POST", body: form(file, { script }) }),
  risk: (body: Schemas["RiskRequest"], signal?: AbortSignal) => post<RiskScore>("/risk", body, signal),

  analyzeText: (text: string, policy_id: string, mode: Mode) => post<TextAnalysis>("/text/analyze", { text, policy_id, mode }),
  redactText: (body: Schemas["TextRedactRequest"]) => post<TextRedaction>("/text/redact", body),

  analyzeVideo: (file: Blob, policy: string, mode: Mode, signal: AbortSignal) =>
    json<Job>(`/videos/analyze?${new URLSearchParams({ policy_id: policy, mode })}`, {
      method: "POST", body: file, headers: { "Content-Type": "application/octet-stream" }, signal,
    }),
  redactVideo: (body: Schemas["VideoRedactRequest"]) => post<Job>("/videos/redact", body),
  job: (id: string) => json<Job>(`/jobs/${id}`),
  jobOutput: async (id: string) => (await request(`/jobs/${id}/output`)).blob(),
  /** `leaving`: the page is closing, the browser must still send the request. */
  deleteJob: (id: string, leaving = false) => request(`/jobs/${id}`, { method: "DELETE", keepalive: leaving }),

  policies: () => json<Policy[]>("/policies"),
  savePolicy: (p: Policy) => post<Policy>("/policies", p),
  deletePolicy: (id: string) => request(`/policies/${id}`, { method: "DELETE" }),
  stats: () => json<StatsSummary>("/stats"),
  clearStats: () => request("/stats", { method: "DELETE" }),
  setup: () => json<Setup>("/setup"),
  install: (id: string) => json<Setup>(`/setup/${id}`, { method: "POST" }),
  quit: () => request("/quit", { method: "POST" }),
  benchmarks: () => json<BenchmarkResults>("/benchmarks"),
};
