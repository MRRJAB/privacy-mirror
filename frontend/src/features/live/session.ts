import { sessionToken } from "../../services/api";

export const CHANNEL = "privacy-mirror.protected-frames";
/** A protected picture older than this is replaced by the opaque screen, in both windows. */
export const STALE_MS = 10_000;
export type ChannelMessage = { type: "frame"; frame: Blob } | { type: "shield" };

export interface LiveStats {
  shown: number;
  refused: number;
  masked: number;
  fps: number;
  latency: number;
  analysis: number;
  reused: boolean;
}
interface Handlers {
  onFrame: (frame: Blob) => void;
  onShield: (reason: string) => void;
  onStats: (s: LiveStats) => void;
  onEnd: (error: string | null) => void;
}
type Verdict = { type: "ready" | "frame" | "blocked"; reason?: string; masked?: number; reused?: boolean; analysis_ms?: number };

/**
 * One frame at a time: capture, wait for the verdict, show the returned frame. The captured picture is never handed to
 * the page: `onFrame` only ever receives what the backend rewrote.
 */
export class LiveSession {
  private socket: WebSocket | null = null;
  private stopped = false;
  private watchdog = 0;
  private readonly video = document.createElement("video");
  private readonly canvas = document.createElement("canvas");
  private stats: LiveStats = { shown: 0, refused: 0, masked: 0, fps: 0, latency: 0, analysis: 0, reused: false };
  private readonly times: number[] = [];
  private waiting: { resolve: (v: { verdict: Verdict; frame: Blob | null }) => void; reject: (e: Error) => void } | null = null;
  private readonly stream: MediaStream;
  private readonly on: Handlers;
  private readonly maxSide: number;

  constructor(stream: MediaStream, on: Handlers, maxSide: number) {
    this.stream = stream;
    this.on = on;
    this.maxSide = maxSide;
  }

  async start(policy: string): Promise<void> {
    this.stream.getVideoTracks().forEach((track) => track.addEventListener("ended", () => this.stop(null)));
    this.video.srcObject = this.stream;
    this.video.muted = true;
    await this.video.play();
    const token = await sessionToken();
    if (this.stopped) return;
    const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/live`);
    socket.binaryType = "blob";
    this.socket = socket;
    let verdict: Verdict | null = null;
    socket.onopen = () => socket.send(JSON.stringify({ token, policy_id: policy }));
    socket.onclose = () => this.stop("The local engine closed the connection. The protected view is covered.");
    socket.onmessage = (e: MessageEvent<string | Blob>) => {
      if (typeof e.data === "string") {
        verdict = JSON.parse(e.data) as Verdict;
        if (verdict.type === "ready") void this.loop();
        else if (verdict.type === "blocked") this.settle(verdict, null);
      } else if (verdict?.type === "frame") {
        this.settle(verdict, e.data);
      }
    };
  }

  private settle(verdict: Verdict, frame: Blob | null) {
    this.waiting?.resolve({ verdict, frame });
    this.waiting = null;
  }

  private arm() {
    window.clearTimeout(this.watchdog);
    this.watchdog = window.setTimeout(() => this.on.onShield("No verified picture for 10 seconds"), STALE_MS);
  }

  private async loop(): Promise<void> {
    this.arm();
    while (!this.stopped) {
      try {
        const captured = performance.now();
        const picture = await this.capture();
        if (this.stopped || !this.socket) return;
        const answer = new Promise<{ verdict: Verdict; frame: Blob | null }>((resolve, reject) => (this.waiting = { resolve, reject }));
        this.socket.send(picture);
        const { verdict, frame } = await answer;
        if (this.stopped) return;
        const now = performance.now();
        if (frame) {
          this.arm();
          this.on.onFrame(frame);
          this.times.push(now);
          while ((this.times[0] ?? now) < now - 10_000) this.times.shift();
          const span = now - (this.times[0] ?? now);
          this.stats = {
            ...this.stats, shown: this.stats.shown + 1, masked: verdict.masked ?? 0, latency: Math.round(now - captured),
            analysis: verdict.analysis_ms ?? 0, reused: verdict.reused ?? false, fps: span > 0 ? ((this.times.length - 1) / span) * 1000 : 0,
          };
        } else {
          this.on.onShield(verdict.reason ?? "refused");
          this.stats = { ...this.stats, refused: this.stats.refused + 1 };
        }
        this.on.onStats(this.stats);
        await new Promise((r) => setTimeout(r, Math.max(0, 100 - (performance.now() - captured)))); // 10 pictures per second at most
      } catch (e) {
        if (!this.stopped) this.stop(e instanceof Error ? e.message : "The capture failed.");
        return;
      }
    }
  }

  private async capture(): Promise<Blob> {
    const { videoWidth: w, videoHeight: h } = this.video;
    if (!w || !h) throw new Error("The captured window has no visible picture.");
    const scale = Math.min(1, this.maxSide / Math.max(w, h));
    this.canvas.width = Math.round(w * scale);
    this.canvas.height = Math.round(h * scale);
    const context = this.canvas.getContext("2d");
    if (!context) throw new Error("This browser cannot read the captured picture.");
    context.drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height);
    return new Promise((resolve, reject) =>
      this.canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("This browser cannot read the captured picture."))), "image/jpeg", 0.92));
  }

  /** Emergency stop: covers the output first, then releases the capture. */
  stop(error: string | null): void {
    if (this.stopped) return;
    this.stopped = true;
    this.on.onShield("Stopped");
    window.clearTimeout(this.watchdog);
    this.stream.getTracks().forEach((track) => track.stop());
    this.video.srcObject = null;
    this.canvas.width = 0;
    this.waiting?.reject(new Error("stopped"));
    this.waiting = null;
    this.socket?.close();
    this.on.onEnd(error);
  }
}
