import { Check, Download, Film, RotateCcw, ShieldCheck, SquareDashedMousePointer, TriangleAlert, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ScoreRing } from "../components/ScoreRing";
import { Button, Notice, PageHeader, Panel, PolicyPicker, Progress, Select, SeverityMark, categoryName } from "../components/ui";
import { DrawLayer, ManualRows, type ManualMask } from "../features/ManualMasks";
import { boxAt } from "../features/tracks";
import { useApp } from "../hooks/app";
import { api, download, message } from "../services/api";
import type { Job, RedactionStyle } from "../types";

const RUNNING = new Set(["queued", "analyzing", "redacting"]);
const clock = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;

export function Video() {
  const { t, prefs, setPrefs, capabilities } = useApp();
  const [source, setSource] = useState<{ url: string; name: string } | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [excluded, setExcluded] = useState<ReadonlySet<string>>(new Set());
  const [manual, setManual] = useState<ManualMask[]>([]);
  const [drawing, setDrawing] = useState(false);
  const [audio, setAudio] = useState(false);
  const [output, setOutput] = useState<{ blob: Blob; url: string } | null>(null);
  const [shown, setShown] = useState<"original" | "protected">("original");
  const [time, setTime] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const player = useRef<HTMLVideoElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const session = useRef<{ id: string | null; abort: AbortController | null; urls: string[] }>({ id: null, abort: null, urls: [] });

  const drop = useCallback(() => {
    const s = session.current;
    s.abort?.abort();
    s.urls.forEach((u) => URL.revokeObjectURL(u));
    // An expired job answers 404: its files are already gone.
    if (s.id) void api.deleteJob(s.id).catch(() => undefined);
    session.current = { id: null, abort: null, urls: [] };
  }, []);
  useEffect(() => {
    // Closing the tab does not unmount the page: without this the video would stay on the disk until it expires.
    const leave = () => { if (session.current.id) void api.deleteJob(session.current.id, true).catch(() => undefined); };
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      drop();
    };
  }, [drop]);

  const reset = () => {
    drop();
    setSource(null);
    setJob(null);
    setOutput(null);
    setError(null);
    setExcluded(new Set());
    setManual([]);
    setDrawing(false);
    setShown("original");
    setTime(0);
  };

  const keep = (blob: Blob) => {
    const url = URL.createObjectURL(blob);
    session.current.urls.push(url);
    return url;
  };

  const open = async (file: File) => {
    reset();
    const abort = new AbortController();
    session.current.abort = abort;
    setSource({ url: keep(file), name: file.name });
    setSending(true);
    try {
      const created = await api.analyzeVideo(file, prefs.policy, prefs.mode, abort.signal);
      if (abort.signal.aborted) {
        void api.deleteJob(created.id).catch(() => undefined);
        return;
      }
      session.current.id = created.id;
      setJob(created);
    } catch (e) {
      if (!abort.signal.aborted) {
        setError(message(e));
        setSource(null);
      }
    }
    setSending(false);
  };

  const id = job?.id;
  const running = job !== null && RUNNING.has(job.state);
  useEffect(() => {
    if (!id || !running) return;
    let alive = true;
    const timer = setInterval(() => {
      void (async () => {
        try {
          const next = await api.job(id);
          if (!alive) return;
          if (next.state === "done") {
            const blob = await api.jobOutput(id);
            if (!alive) return;
            setOutput({ blob, url: keep(blob) });
            setShown("protected");
          }
          if (next.state === "failed") setError(next.error ?? "The video could not be processed.");
          setJob(next);
        } catch (e) {
          if (alive) setError(message(e));
        }
      })();
    }, 400);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [id, running]);

  const protect = async () => {
    if (!job) return;
    setError(null);
    setOutput(null);
    setDrawing(false);
    setShown("original");
    try {
      setJob(await api.redactVideo({ job_id: job.id, excluded_tracks: [...excluded], manual_regions: manual.map((m) => ({ bounding_box: m.box, first_frame: m.first, last_frame: m.last })), style: prefs.style, padding: prefs.padding, keep_audio: audio }));
    } catch (e) {
      setError(message(e));
    }
  };

  const a = job?.analysis;
  const frame = a ? Math.floor(time * a.video.fps + 0.001) : 0;
  const v = job?.verification;
  const outdated = a ? a.policy_id !== prefs.policy : false;
  const limits = capabilities?.limits;
  const noVideo = capabilities?.capabilities.find((c) => c.name === "video" && !c.available);

  return (
    <>
      <PageHeader title={t("video.title")} lead={t("video.lead")}>
        <PolicyPicker disabled={running || sending} modes={false} />
        {source && <Button icon={<RotateCcw className="size-4" />} onClick={reset}>{t("common.start_over")}</Button>}
      </PageHeader>
      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
      {outdated && <div className="mb-4"><Notice kind="warn">These findings come from the previous policy. Open the video again to use the new one.</Notice></div>}
      {noVideo && <div className="mb-4"><Notice kind="warn">{noVideo.detail} Install FFmpeg, then restart Privacy Mirror.</Notice></div>}
      <input ref={input} type="file" accept="video/mp4,video/quicktime,video/webm,.mov" className="hidden" aria-label="Choose a video" onChange={(e) => { const f = e.target.files?.[0]; if (f) void open(f); e.target.value = ""; }} />
      {!source ? (
        <div onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) void open(f); }} className="grid min-h-[400px] place-items-center rounded-2xl border-2 border-dashed border-line bg-surface px-6 text-center">
          <div>
            <Film className="mx-auto size-10 text-accent" strokeWidth={1.5} aria-hidden />
            <p className="mt-4 text-lg font-semibold">Drop a screen recording here</p>
            <p className="mt-1 text-sm text-muted">MP4, MOV or WebM, up to {limits?.video_seconds ?? 180} seconds and {limits?.video_mb ?? 300} MB.</p>
            <Button variant="primary" className="mt-6" disabled={noVideo !== undefined} onClick={() => input.current?.click()}>Choose a video</Button>
            <p className="mx-auto mt-6 max-w-md text-xs text-muted">No frame is skipped, so a recording where everything moves can take much longer than its own duration.</p>
          </div>
        </div>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
          <div className="min-w-0 space-y-4">
            <Panel>
              {output && (
                <div className="flex gap-1 border-b border-line p-2" role="group" aria-label="Version shown">
                  {(["original", "protected"] as const).map((k) => <Button key={k} variant={shown === k ? "primary" : "ghost"} aria-pressed={shown === k} onClick={() => setShown(k)}>{k === "original" ? "Original" : "Protected"}</Button>)}
                </div>
              )}
              <div className="relative bg-bg" dir="ltr">
                <video ref={player} key={shown} src={shown === "protected" && output ? output.url : source.url} controls playsInline className="block max-h-[62dvh] w-full"
                  onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)} onSeeked={(e) => setTime(e.currentTarget.currentTime)} />
                {a && shown === "original" && (
                  <svg viewBox={`0 0 ${a.video.width} ${a.video.height}`} className="pointer-events-none absolute inset-0 size-full" aria-hidden>
                    {a.tracks.map((track) => {
                      const b = boxAt(track, frame);
                      return b && <rect key={track.id} x={b[0]} y={b[1]} width={b[2]} height={b[3]} fill="var(--critical)" fillOpacity={excluded.has(track.id) ? 0 : 0.2} stroke="var(--critical)" strokeWidth={a.video.width / 500} />;
                    })}
                    {manual.filter((m) => m.first <= frame && frame <= m.last).map((m) => <rect key={m.id} {...m.box} fill="var(--accent)" fillOpacity="0.3" stroke="var(--accent)" strokeWidth={a.video.width / 500} />)}
                  </svg>
                )}
                {a && shown === "original" && drawing && (
                  <DrawLayer width={a.video.width} height={a.video.height} onDraw={(box) => {
                    setManual((old) => [...old, { id: crypto.randomUUID(), box, first: 0, last: a.video.frames - 1 }]);
                    setDrawing(false);
                  }} />
                )}
              </div>
            </Panel>
            {(sending || running) && (
              <Panel className="p-4">
                <Progress value={job?.progress ?? 0} label={sending ? "Copying the file to the local engine" : job?.stage ?? ""} />
                <div className="mt-3 flex justify-end"><Button icon={<X className="size-4" />} onClick={reset}>{t("common.cancel")}</Button></div>
              </Panel>
            )}
            {a && (
              <Panel title="Timeline" action={
                <Button variant={drawing ? "primary" : "ghost"} aria-pressed={drawing} disabled={running} icon={<SquareDashedMousePointer className="size-4" />}
                  onClick={() => { player.current?.pause(); setShown("original"); setDrawing(!drawing); }}>{t("shot.add")}</Button>}>
                {a.tracks.length === 0 ? <p className="px-4 py-5 text-sm text-muted">The checks that ran found nothing sensitive. Watch the video yourself before you share it.</p> : (
                  <ul className="divide-y divide-line" data-testid="timeline">{a.tracks.map((track) => (
                    <li key={track.id} className="grid grid-cols-[minmax(0,200px)_minmax(0,1fr)] items-center gap-3 px-4 py-2">
                      <label className="flex items-center gap-2.5 text-sm">
                        <input type="checkbox" className="size-4 accent-(--accent)" checked={!excluded.has(track.id)} disabled={running}
                          onChange={() => setExcluded((old) => { const next = new Set(old); if (!next.delete(track.id)) next.add(track.id); return next; })} />
                        <span className="truncate" title={track.explanation}>{categoryName(track.category)}</span><SeverityMark severity={track.severity} label={false} />
                      </label>
                      <button type="button" aria-label={`Go to ${clock(track.first_frame / a.video.fps)}`} className="relative h-6 rounded bg-raised" dir="ltr"
                        onClick={() => { if (player.current) player.current.currentTime = (track.boxes[0]?.[0] ?? 0) / a.video.fps + 0.01; }}>
                        <span className={`absolute inset-y-1 min-w-1 rounded-sm ${excluded.has(track.id) ? "border border-dashed border-muted" : "bg-accent"}`}
                          style={{ left: `${(track.first_frame / a.video.frames) * 100}%`, width: `${((track.last_frame - track.first_frame + 1) / a.video.frames) * 100}%` }} />
                        <span className="absolute inset-y-0 w-px bg-ink" style={{ left: `${Math.min(100, (frame / a.video.frames) * 100)}%` }} />
                      </button>
                    </li>
                  ))}</ul>
                )}
                {manual.length > 0 && <ManualRows masks={manual} frame={frame} fps={a.video.fps} disabled={running} onChange={setManual} />}
              </Panel>
            )}
          </div>
          <aside className="space-y-4">
            {a && (
              <>
                <Panel className="p-4">
                  <ScoreRing risk={a.risk} caption="in the original video" />
                  <dl className="mt-4 space-y-1.5 border-t border-line pt-3 text-sm">
                    {[["Duration", `${clock(a.video.duration_s)} at ${a.video.fps} fps`], ["Resolution", `${a.video.width} × ${a.video.height}`], ["Frames checked", String(a.coverage.frames_decoded)], ["Read again after a change", String(a.coverage.frames_analyzed)], ["Identical to a frame already read", String(a.coverage.frames_reused)]].map(([k, x]) => (
                      <div key={k} className="flex justify-between gap-3"><dt className="text-muted">{k}</dt><dd className="tabular-nums">{x}</dd></div>))}
                  </dl>
                </Panel>
                {a.engines.filter((e) => e.status !== "ok").map((e) => <Notice key={e.name} kind="warn">{e.detail}</Notice>)}
                <Panel className="space-y-3 p-4">
                  <Select label={t("shot.style")} value={prefs.style} disabled={running} onChange={(e) => setPrefs({ style: e.target.value as RedactionStyle })}>
                    {(["opaque", "label", "pixelate", "blur"] as const).map((x) => <option key={x} value={x}>{t(`style.${x}`)}</option>)}
                  </Select>
                  {(prefs.style === "blur" || prefs.style === "pixelate") && <Notice kind="warn">{t("style.warning")}</Notice>}
                  {a.video.has_audio && (
                    <label className="flex items-start gap-2.5 text-sm"><input type="checkbox" className="mt-1 size-4 accent-(--accent)" checked={audio} disabled={running} onChange={(e) => setAudio(e.target.checked)} />
                      <span>Keep the sound<span className="block text-xs text-muted">Removed by default: masks do not protect what is said out loud.</span></span></label>
                  )}
                  <Button variant="primary" className="w-full" icon={<ShieldCheck className="size-4" />} disabled={running} onClick={() => void protect()}>Create the protected video</Button>
                  {output && <Button className="w-full" icon={<Download className="size-4" />} onClick={() => download(output.blob, "protected.mp4")}>{t("shot.export")}</Button>}
                </Panel>
              </>
            )}
            {v && output && (
              <Panel title="Verification of the exported file" className="text-sm">
                <ul className="divide-y divide-line" data-testid="video-report">
                  {([[v.residual === 0, v.detail],
                    [!v.still_readable?.length, v.still_readable?.length ? `Still readable: ${v.still_readable.map(categoryName).join(", ")}.` : `The detectors found nothing to mask in ${v.frames_reread} frames read again.`],
                    [!v.audio_present, v.audio_present ? "The sound was kept at your request. Listen to it before you share." : "No sound track."], [v.metadata_tags.length === 0, v.metadata_tags.length ? `Remaining tags: ${v.metadata_tags.join(", ")}` : "No title, author, location or device tag."]] as const).map(([ok, text]) => (
                    <li key={text} className="flex gap-3 px-4 py-2.5">{ok ? <Check className="mt-0.5 size-4 shrink-0 text-ok" aria-label="passed" /> : <TriangleAlert className="mt-0.5 size-4 shrink-0 text-medium" aria-label="warning" />}<span>{text}</span></li>
                  ))}
                </ul>
                <p className="border-t border-line px-4 py-2.5 text-xs text-muted">{v.frames_checked} exported frames were decoded again. This is an additional control, not a guarantee.</p>
              </Panel>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
