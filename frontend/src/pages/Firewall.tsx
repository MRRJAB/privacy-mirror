import { ClipboardCheck, Copy, Download, FileUp, ShieldCheck } from "lucide-react";
import { useRef, useState } from "react";
import { ScoreRing } from "../components/ScoreRing";
import { Button, Notice, PageHeader, Panel, PolicyPicker, SEVERITY_TEXT, SeverityMark, categoryName } from "../components/ui";
import { splitByRanges } from "../features/codepoints";
import { decodeText } from "../features/decodeText";
import { useApp } from "../hooks/app";
import { api, download, message } from "../services/api";
import type { TextAnalysis, TextRedaction } from "../types";

const random = (n: number) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (v) => "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"[v % 55]).join("");
const example = () => `Summarise this case for the weekly report.

Client: Sarah Martin
IBAN: FR76 3000 6000 0112 3456 7890 189
Phone: +33 6 12 34 56 78
API Key: ${"sk"}_live_${random(24)}

Sarah Martin reports that two invoices were charged twice in March.
She can be reached at sarah.martin@example.com.`;
const TEXT_FILE = /\.(txt|md|csv|json|ya?ml|log|env|ini|toml|xml|html|py|js|ts|sql)$|^\.env/i;

export function Firewall() {
  const { t, prefs, capabilities } = useApp();
  const [text, setText] = useState("");
  const [analysis, setAnalysis] = useState<{ text: string; result: TextAnalysis } | null>(null);
  const [kept, setKept] = useState<ReadonlySet<string>>(new Set());
  const [safe, setSafe] = useState<TextRedaction | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  /** Changes with every request and every edit: only the answer to the latest one may be shown, and copied. */
  const turn = useRef(0);

  const run = async (work: (live: () => boolean) => Promise<void>) => {
    const mine = ++turn.current;
    const live = () => mine === turn.current;
    setBusy(true);
    setError(null);
    try {
      await work(live);
    } catch (e) {
      if (live()) setError(message(e));
    } finally {
      if (live()) setBusy(false);
    }
  };
  const edit = (value: string) => {
    turn.current += 1;
    setBusy(false);
    setText(value);
    setAnalysis(null);
    setSafe(null);
  };
  const protect = async (source: string, result: TextAnalysis, visible: ReadonlySet<string>, live: () => boolean) => {
    setCopied(false);
    setSafe(null); // never offer the previous version while the new one is on its way
    const next = await api.redactText({
      text: source, policy_id: prefs.policy, mode: prefs.mode,
      spans: result.detections.filter((d) => !visible.has(d.id)).map(({ start, end, category }) => ({ start, end, category })),
    });
    if (live()) setSafe(next);
  };
  const check = () => run(async (live) => {
    const result = await api.analyzeText(text, prefs.policy, prefs.mode);
    if (!live()) return;
    const visible = new Set(result.detections.filter((d) => d.recommended_action === "NONE").map((d) => d.id));
    setAnalysis({ text, result });
    setKept(visible);
    await protect(text, result, visible, live);
  });
  const toggle = (id: string) => {
    if (!analysis) return;
    const next = new Set(kept);
    if (!next.delete(id)) next.add(id);
    setKept(next);
    void run((live) => protect(analysis.text, analysis.result, next, live));
  };
  const load = (f: File) => run(async (live) => {
    let content: string;
    if (f.type.startsWith("image/")) content = (await api.extractText(f)).text;
    else if (f.type.startsWith("text/") || TEXT_FILE.test(f.name)) content = decodeText(await f.arrayBuffer());
    else throw new Error("Unsupported file. Import a plain text file or a picture. PDF and Word documents can hide content and are not supported.");
    if (live()) edit(content);
  });
  const outdated = analysis !== null && (analysis.result.policy_id !== prefs.policy || analysis.result.mode !== prefs.mode);
  const limit = capabilities?.limits.text_chars ?? 200_000;

  return (
    <>
      <PageHeader title={t("fw.title")} lead={t("fw.lead")}><PolicyPicker disabled={busy} /></PageHeader>
      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
      {outdated && <div className="mb-4"><Notice kind="warn">The result comes from the previous policy or analysis mode. Check the text again to use the new one.</Notice></div>}
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title={t("fw.input")} action={
          <div className="-me-2 flex flex-wrap gap-1">
            <Button variant="ghost" onClick={() => edit(example())}>{t("shot.sample")}</Button>
            <Button variant="ghost" icon={<FileUp className="size-4" />} onClick={() => file.current?.click()}>{t("fw.import")}</Button>
            <input ref={file} type="file" className="hidden" aria-label={t("fw.import")} onChange={(e) => { const f = e.target.files?.[0]; if (f) void load(f); e.target.value = ""; }} />
          </div>}>
          <textarea value={text} dir="auto" spellCheck={false} aria-label={t("fw.input")} maxLength={limit} placeholder="Paste the prompt, e-mail or log you are about to share."
            onChange={(e) => edit(e.target.value)} className="block h-80 w-full resize-y bg-transparent p-4 font-mono text-sm leading-relaxed placeholder:text-muted" />
          <div className="flex items-center justify-between border-t border-line px-4 py-3">
            <span className="text-xs text-muted tabular-nums">{text.length.toLocaleString("en")} characters</span>
            <Button variant="primary" icon={<ShieldCheck className="size-4" />} disabled={busy || !text.trim()} onClick={() => void check()}>{busy ? "Checking…" : t("fw.check")}</Button>
          </div>
        </Panel>
        <Panel title={t("fw.output")}>
          <pre dir="auto" data-testid="safe-text" className="h-80 overflow-auto p-4 font-mono text-sm leading-relaxed break-words whitespace-pre-wrap">
            {safe ? safe.text.split(/(\[[A-Z_]+_\d{3}\])/).map((p, i) => (i % 2 ? <span key={i} className="rounded bg-ok/15 px-0.5 text-ok">{p}</span> : p))
              : <span className="text-muted">The protected version appears here. The same value always gets the same placeholder, so the text keeps its meaning.</span>}
          </pre>
          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line px-4 py-3">
            <Button disabled={!safe} icon={<Download className="size-4" />} onClick={() => safe && download(new Blob([safe.text], { type: "text/plain" }), "protected.txt")}>Download</Button>
            <Button variant="primary" disabled={!safe} icon={copied ? <ClipboardCheck className="size-4" /> : <Copy className="size-4" />}
              onClick={() => safe && void run(async () => { await navigator.clipboard.writeText(safe.text); setCopied(true); })}>{copied ? t("fw.copied") : t("fw.copy")}</Button>
          </div>
        </Panel>
      </div>
      {analysis && (
        <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
          <Panel title="What was found">
            <p className="border-b border-line px-4 py-2 text-xs text-muted">Select a highlighted value to keep it visible or to replace it.</p>
            <div dir="auto" className="max-h-96 overflow-auto p-4 font-mono text-sm leading-loose break-words whitespace-pre-wrap">
              {splitByRanges(analysis.text, analysis.result.detections).map(({ text: piece, item }, i) => item ? (
                <button key={item.id} type="button" onClick={() => toggle(item.id)} aria-pressed={!kept.has(item.id)} title={`${categoryName(item.category)}: ${item.explanation}`}
                  className={`rounded border border-current px-1 text-start ${SEVERITY_TEXT[item.severity]} ${kept.has(item.id) ? "border-dashed opacity-70" : "bg-current/10"}`}>{piece}</button>
              ) : <span key={i}>{piece}</span>)}
            </div>
          </Panel>
          <div className="space-y-4">
            <Panel className="p-4"><ScoreRing risk={safe?.risk ?? analysis.result.risk} caption={safe ? t("shot.score_after") : undefined} />
              <p className="mt-3 border-t border-line pt-3 text-sm text-muted">Before protection: <span className="font-semibold text-ink tabular-nums">{analysis.result.risk.score}</span></p></Panel>
            {analysis.result.engines.filter((e) => e.status !== "ok").map((e) => <Notice key={e.name} kind="warn">{e.detail}</Notice>)}
            <Panel title={`${t("shot.findings")} (${analysis.result.detections.length})`}>
              {analysis.result.detections.length === 0 && <p className="px-4 py-4 text-sm text-muted">The checks that ran found nothing sensitive. Read the text once more yourself.</p>}
              <ul className="max-h-72 divide-y divide-line overflow-y-auto">{analysis.result.detections.map((d) => (
                <li key={d.id} className="px-4 py-2 text-sm"><span className="flex items-center gap-2.5 font-medium">{categoryName(d.category)}<SeverityMark severity={d.severity} /></span><span className="text-xs text-muted">{d.explanation}</span></li>
              ))}</ul>
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
