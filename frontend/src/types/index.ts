import type { components } from "./api";

type S = components["schemas"];
export type BoundingBox = S["BoundingBox"];
export type Setup = S["Setup"];
export type Capabilities = S["Capabilities"];
export type Category = S["Category"];
export type Detection = S["Detection"];
export type EngineStatus = S["EngineStatus"];
export type ImageAnalysis = S["ImageAnalysis"];
export type ImageRedactionRequest = S["ImageRedactionRequest"];
export type Job = S["Job"];
export type Mode = S["Mode"];
export type Policy = S["Policy"];
export type RedactionStyle = S["RedactionStyle"];
export type RiskScore = S["RiskScore"];
export type Severity = S["Severity"];
export type StatsSummary = S["StatsSummary"];
export type TextAnalysis = S["TextAnalysis"];
export type TextDetection = S["TextDetection"];
export type TextRedaction = S["TextRedaction"];
export type VerificationReport = S["VerificationReport"];
export type VerificationRequest = S["VerificationRequest"];
export type VideoTrack = S["VideoTrack"];
export type Schemas = S;

export const SEVERITIES: Severity[] = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"];
export const severityRank = (s: Severity) => SEVERITIES.length - 1 - SEVERITIES.indexOf(s);

/** Events of POST /images/analyze/stream, emitted while the detectors really run. */
export type AnalysisEvent =
  | { type: "stage"; stage: string; status: "running" | EngineStatus["status"]; duration_ms?: number }
  | { type: "text_regions"; boxes: [number, number, number, number][] }
  | { type: "detections"; items: Detection[] }
  | { type: "result"; result: ImageAnalysis }
  | { type: "error"; code: string; message: string };

export interface BenchmarkMode {
  label: string;
  images: number;
  entities: number;
  precision: number;
  recall: number;
  f1: number;
  critical_recall: number;
  critical_fully_hidden: number;
  effective_coverage: number;
  negative_images: number;
  negative_images_with_alert: number;
  latency_ms: { mean: number; median: number; p95: number };
  peak_rss_mb: number;
  recall_by_category: Record<string, { n: number; recall: number }>;
}
export interface BenchmarkResults {
  environment: { date: string; cpu: string; os: string; ram_gb: number; split: string; seed: number };
  modes: Record<string, BenchmarkMode>;
}
