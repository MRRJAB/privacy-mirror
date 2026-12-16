import { Check, ClipboardPaste, Columns2, Download, Eye, EyeOff, ImageUp, Pencil, Redo2, RotateCcw, ShieldCheck, SquareDashedMousePointer, Trash2, TriangleAlert, Undo2, X, ZoomIn, ZoomOut } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { ScoreRing } from "../components/ScoreRing";
import { Button, IconButton, Notice, PageHeader, Panel, PolicyPicker, Select, SeverityMark, categoryName } from "../components/ui";
import { CompareSlider } from "../features/studio/CompareSlider";
import { Certainty, DetectionPanel, Limits, ReadingPanel, type Options } from "../features/studio/DetectionPanels";
import { ImageCanvas } from "../features/studio/ImageCanvas";
import { syntheticScreenshot } from "../features/studio/sample";
import { useStudio, type Format } from "../features/studio/useStudio";
import { useApp } from "../hooks/app";
import type { Key } from "../i18n/en";
import { download } from "../services/api";
import type { ImageAnalysis, RedactionStyle, VerificationReport } from "../types";

/** The browser edition has fewer detectors, no analysis modes and only masks that cannot be reversed. */
const WEB = __EDITION__ === "web";
const STAGES = new Set(["start", "load", "ocr", "text", "faces", "codes"]);
const stem = (name: string) => name.replace(/\.[^.]*$/, "").replace(/[^\p{L}\p{N} _-]/gu, "_").slice(0, 80) || "picture";

export function Screenshot() {
  const { t, prefs, setPrefs } = useApp();
  const s = useStudio();
  const { analyze } = s;
  const [view, setView] = useState<"edit" | "compare">("edit");
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const open = useCallback((file: Blob, name: string) => {
    setView("edit");
    setSelected(null);
    setAdding(false);
    setZoom(1);
    setSize(null);
    const probe = new Image();
    const url = URL.createObjectURL(file);
    probe.onload = () => {
      setSize({ width: probe.naturalWidth, height: probe.naturalHeight });
      URL.revokeObjectURL(url);
    };
    probe.onerror = () => URL.revokeObjectURL(url); // the backend explains why the file is refused
    probe.src = url;
    void analyze(file, name);
  }, [analyze]);

  useEffect(() => {
    const paste = (e: ClipboardEvent) => {
      const file = [...(e.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
      if (file) open(file, "pasted");
    };
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, [open]);

  const { undo, redo } = s;
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.target instanceof HTMLInputElement) return;
      const k = e.key.toLowerCase();
      if (k === "z" || k === "y") {
        e.preventDefault();
        if (k === "y" || e.shiftKey) redo();
        else undo();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [undo, redo]);

  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const file = e.dataTransfer.files[0];
    if (file) open(file, file.name);
  };

  const dims = s.analysis ?? size;
  const masked = s.regions.filter((r) => r.masked).length;
  const protectAll = async () => {
    await s.protectAll();
    setView("compare");
  };
  const applySelected = async () => {
    await s.protect(s.regions);
    setView("compare");
  };

  return (
    <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
      <PageHeader title={t("shot.title")} lead={t("shot.lead")}>
        <PolicyPicker disabled={s.live !== null} modes={!WEB} />
        {s.source && <Button icon={<RotateCcw className="size-4" />} onClick={s.reset}>{t("common.start_over")}</Button>}
      </PageHeader>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" aria-label={t("shot.choose")}
        onChange={(e) => { const f = e.target.files?.[0]; if (f) open(f, f.name); e.target.value = ""; }} />
      <DetectionPanel options={s.options} onChange={s.setOptions} disabled={s.live !== null} />
      {s.error && <div className="mb-4"><Notice kind="error">{s.error}</Notice></div>}

      {!s.source || (!s.live && !s.analysis) ? (
        <div className={`grid min-h-[440px] place-items-center rounded-2xl border-2 border-dashed px-6 text-center transition ${over ? "border-accent bg-raised" : "border-line bg-surface"}`}>
          <div className="py-12">
            <ImageUp className="mx-auto size-10 text-accent" strokeWidth={1.5} aria-hidden />
            <p className="mt-4 text-lg font-semibold">{t("shot.drop")}</p>
            <p className="mt-1 flex items-center justify-center gap-2 text-sm text-muted"><ClipboardPaste className="size-4" aria-hidden />{t("shot.drop_hint")}</p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Button variant="primary" onClick={() => input.current?.click()}>{t("shot.choose")}</Button>
              <Button onClick={() => void syntheticScreenshot().then((b) => open(b, "synthetic-example"))}>{t("shot.sample")}</Button>
            </div>
          </div>
        </div>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
          <div className="min-w-0 space-y-4">
            <Panel>
              <div className="flex min-h-13 flex-wrap items-center gap-1 border-b border-line px-2 py-1.5" role="toolbar" aria-label="Picture tools">
                {s.live ? (
                  <>
                    <p role="status" className="px-2 text-sm">{t(`stage.${STAGES.has(s.live.stage) ? s.live.stage : "start"}` as Key)}…</p>
                    <Button className="ms-auto" icon={<X className="size-4" />} onClick={s.reset}>{t("common.cancel")}</Button>
                  </>
                ) : (
                  <>
                    <IconButton label={t("shot.edit")} active={view === "edit"} onClick={() => setView("edit")}><Pencil className="size-4" /></IconButton>
                    <IconButton label={t("shot.compare")} active={view === "compare"} disabled={!s.output} onClick={() => setView("compare")}><Columns2 className="size-4" /></IconButton>
                    <span className="mx-1 h-5 w-px bg-line" />
                    <IconButton label={t("shot.add")} active={adding} disabled={view !== "edit"} onClick={() => setAdding(!adding)}><SquareDashedMousePointer className="size-4" /></IconButton>
                    <IconButton label={t("shot.delete")} disabled={view !== "edit" || !selected}
                      onClick={() => { s.commit(s.regions.filter((r) => r.id !== selected)); setSelected(null); }}><Trash2 className="size-4" /></IconButton>
                    <IconButton label={t("shot.undo")} disabled={!s.canUndo} onClick={s.undo}><Undo2 className="size-4 rtl:-scale-x-100" /></IconButton>
                    <IconButton label={t("shot.redo")} disabled={!s.canRedo} onClick={s.redo}><Redo2 className="size-4 rtl:-scale-x-100" /></IconButton>
                    <span className="mx-1 h-5 w-px bg-line" />
                    <IconButton label="Zoom out" disabled={view !== "edit" || zoom <= 1} onClick={() => setZoom(zoom - 0.5)}><ZoomOut className="size-4" /></IconButton>
                    <IconButton label="Zoom in" disabled={view !== "edit" || zoom >= 4} onClick={() => setZoom(zoom + 0.5)}><ZoomIn className="size-4" /></IconButton>
                    <div className="ms-auto flex flex-wrap gap-2 py-0.5">
                      {s.output && !s.stale && view === "compare" ? (
                        <>
                          <Button icon={<ShieldCheck className="size-4" />} disabled={s.busy !== null} onClick={() => void s.verify()}>{s.busy === "verify" ? "Verifying…" : t("shot.verify")}</Button>
                          <Button variant="primary" icon={<Download className="size-4" />} onClick={() => s.output && download(s.output.blob, `${stem(s.source?.name ?? "")}-protected.${s.format === "jpeg" ? "jpg" : s.format}`)}>{t("shot.export")}</Button>
                        </>
                      ) : (
                        <>
                          <Button disabled={s.busy !== null || masked === s.regions.length} onClick={() => void applySelected()}>{t("shot.protect_selected")} ({masked})</Button>
                          <Button variant="primary" icon={<ShieldCheck className="size-4" />} disabled={s.busy !== null} onClick={() => void protectAll()}>{s.busy === "protect" ? "Protecting…" : t("shot.protect_all")}</Button>
                        </>
                      )}
                    </div>
                  </>
                )}
              </div>
              <div className="max-h-[74dvh] overflow-auto bg-bg/60 p-3">
                {dims && (view === "compare" && s.output
                  ? <CompareSlider before={s.source.url} after={s.output.url} width={dims.width} height={dims.height} />
                  : <ImageCanvas src={s.source.url} width={dims.width} height={dims.height} regions={s.regions} live={s.live} selected={selected} adding={adding} zoom={zoom}
                      onSelect={setSelected} onCommit={s.commit} onAdded={() => setAdding(false)} />)}
              </div>
            </Panel>
            {s.analysis && <Limits analysis={s.analysis} />}
            {s.outdated && (
              <Notice kind="warn" action={<Button onClick={() => s.source && open(s.source.file, s.source.name)}>Analyse again</Button>}>
                These findings come from the previous settings. Analysing again replaces the masks you edited.
              </Notice>
            )}
            {s.stale && <Notice kind="warn">You changed the masks or their settings. The protected file is out of date: apply the masks again before you export.</Notice>}
            {s.report && <Report report={s.report} />}
          </div>

          <aside className="min-w-0 space-y-4">
            {s.analysis && (
              <Panel className="p-4">
                <ScoreRing risk={s.output && !s.stale ? s.output.risk : s.analysis.risk} caption={s.output && !s.stale ? t("shot.score_after") : undefined} />
                <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-line pt-3 text-sm">
                  <div><dt className="text-xs text-muted">{t("shot.findings")}</dt><dd className="font-semibold tabular-nums" data-testid="count">{s.analysis.detections.length}</dd></div>
                  <div><dt className="text-xs text-muted">{t("shot.critical")}</dt><dd className="font-semibold tabular-nums">{s.analysis.risk.critical}</dd></div>
                  <div><dt className="text-xs text-muted">{t("shot.time")}</dt><dd className="font-semibold tabular-nums">{(s.analysis.duration_ms / 1000).toFixed(1)} s</dd></div>
                </dl>
              </Panel>
            )}
            <Panel title={t("shot.findings")}>
              {s.live && s.live.detections.length === 0 && <p className="px-4 py-5 text-sm text-muted">Findings appear here as the detectors report them.</p>}
              {s.analysis && s.regions.length === 0 && <p className="px-4 py-5 text-sm text-muted">{t("shot.none")}</p>}
              <ul className="max-h-[420px] divide-y divide-line overflow-y-auto">
                {(s.live ? s.live.detections.map((d) => ({ id: `${d.category}-${d.bounding_box.x}-${d.bounding_box.y}`, detection: d, masked: true, box: d.bounding_box })) : s.regions).map((r) => (
                  <li key={r.id} data-testid="finding" className={`box-in flex items-start gap-2 py-2.5 ps-4 pe-2 ${selected === r.id ? "bg-raised" : ""}`}>
                    <button type="button" disabled={s.live !== null} className="min-w-0 flex-1 text-start" onClick={() => { setView("edit"); setSelected(r.id); }}>
                      <span className="flex flex-wrap items-center gap-x-2.5 text-sm font-medium">{r.detection?.entity || categoryName(r.detection?.category ?? "MANUAL")}{r.detection && <SeverityMark severity={r.detection.severity} />}</span>
                      <span className="block text-xs text-muted">{r.detection?.explanation ?? "Area you added by hand"}</span>
                      {r.detection && <Certainty detection={r.detection} />}
                    </button>
                    {!s.live && (
                      <IconButton label={r.masked ? "Keep this visible" : "Mask this"} onClick={() => s.commit(s.regions.map((x) => (x.id === r.id ? { ...x, masked: !x.masked } : x)))}>
                        {r.masked ? <EyeOff className="size-4 text-ok" /> : <Eye className="size-4" />}
                      </IconButton>
                    )}
                  </li>
                ))}
              </ul>
            </Panel>
            {s.analysis && (
              <>
                <Panel className="space-y-3 p-4">
                  <Select label={t("shot.style")} value={prefs.style} onChange={(e) => setPrefs({ style: e.target.value as RedactionStyle })}>
                    {(WEB ? (["opaque", "label"] as const) : (["opaque", "label", "pixelate", "blur"] as const)).map((v) => <option key={v} value={v}>{t(`style.${v}`)}</option>)}
                  </Select>
                  {(prefs.style === "blur" || prefs.style === "pixelate") && <Notice kind="warn">{t("style.warning")}</Notice>}
                  <label className="flex items-center gap-3 text-sm text-muted">{t("shot.padding")}
                    <input type="range" min="0" max="20" value={prefs.padding} className="min-w-0 flex-1 accent-(--accent)" onChange={(e) => setPrefs({ padding: Number(e.target.value) })} />
                    <span className="w-11 text-end text-ink tabular-nums">{prefs.padding} px</span>
                  </label>
                  <Select label={t("shot.format")} value={s.format} onChange={(e) => s.setFormat(e.target.value as Format)}>
                    <option value="png">PNG</option><option value="jpeg">JPEG</option><option value="webp">WebP</option>
                  </Select>
                </Panel>
                <Details analysis={s.analysis} file={s.source.file} script={s.options.script} />
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

function Details({ analysis, file, script }: { analysis: ImageAnalysis; file: Blob; script: Options["script"] }) {
  const { t } = useApp();
  return (
    <Panel className="divide-y divide-line text-sm">
      <details className="group px-4 py-3">
        <summary className="font-medium">{t("shot.metadata")} <span className="text-muted">({analysis.metadata.length})</span></summary>
        {analysis.metadata.length === 0 ? <p className="mt-2 text-muted">None found in the original file.</p> : (
          <ul className="mt-2 space-y-1.5">{analysis.metadata.map((m) => (
            <li key={m.category}><span className="flex items-center gap-2"><SeverityMark severity={m.severity} label={false} />{categoryName(m.category)}</span><span className="block text-xs break-words text-muted">{m.fields.join(", ")}</span></li>
          ))}</ul>
        )}
        <p className="mt-2 text-xs text-muted">The exported file is rebuilt from pixels: none of this is copied to it.</p>
      </details>
      <details className="px-4 py-3" open={analysis.engines.some((e) => e.status !== "ok")}>
        <summary className="font-medium">{t("shot.engines")}</summary>
        <ul className="mt-2 space-y-1">{analysis.engines.map((e) => (
          <li key={e.name} className="flex flex-wrap items-center gap-2">
            {e.status === "ok" ? <Check className="size-4 text-ok" aria-label="ran" /> : <TriangleAlert className="size-4 text-medium" aria-label={e.status} />}
            <span className="font-mono text-xs">{e.name}</span><span className="ms-auto text-xs text-muted tabular-nums">{e.duration_ms} ms</span>
            {e.detail && <span className="w-full text-xs text-medium">{e.detail}</span>}
          </li>
        ))}</ul>
      </details>
      <ReadingPanel key={analysis.duration_ms} file={file} analysis={analysis} script={script} />
    </Panel>
  );
}

const TITLES = { masked_regions: "Masked areas", readable_content: "Readable content", metadata: "Metadata", engines: "Detectors", reading: "Reading of the text" };

function Report({ report }: { report: VerificationReport }) {
  return (
    <Panel title="Verification of the exported file">
      <ul className="divide-y divide-line" data-testid="report">{report.checks.map((c) => (
        <li key={c.name} data-status={c.status} className="flex items-start gap-3 px-4 py-2.5 text-sm">
          {c.status === "pass" ? <Check className="mt-0.5 size-4 text-ok" aria-label="passed" /> : c.status === "warn" ? <TriangleAlert className="mt-0.5 size-4 text-medium" aria-label="warning" /> : <X className="mt-0.5 size-4 text-critical" aria-label="failed" />}
          <span><span className="font-medium">{TITLES[c.name]}.</span> <span className="text-muted">{c.detail}</span></span>
        </li>
      ))}</ul>
      {report.residual.length > 0 && <p className="border-t border-line px-4 py-2.5 text-sm">Still readable: {report.residual.map((d) => categoryName(d.category)).join(", ")}</p>}
      <p className="border-t border-line px-4 py-2.5 text-xs text-muted">{report.disclaimer}</p>
    </Panel>
  );
}
