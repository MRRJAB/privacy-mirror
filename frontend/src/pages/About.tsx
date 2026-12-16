import { Check, Minus, X } from "lucide-react";
import { Button, Notice, PageHeader, Panel } from "../components/ui";
import { useApp } from "../hooks/app";

const NAMES: Record<string, string> = {
  ocr: "Text recognition", rules: "Pattern rules", context: "Context rules", ner: "Name recognition", faces: "Face detection",
  codes: "QR codes and barcodes", video: "Video", llm: "Local language model",
};

export function About() {
  const { t, capabilities, online, refresh } = useApp();
  return (
    <>
      <PageHeader title={t("about.title")} lead="What runs on this computer, and what it cannot do."><Button onClick={() => void refresh()}>Check again</Button></PageHeader>
      {online === false && <div className="mb-5"><Notice kind="error">The local engine does not answer. Start it with the start script, then select Check again.</Notice></div>}
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Panel title="Detectors">
          <ul className="divide-y divide-line">{capabilities?.capabilities.map((c) => (
            <li key={c.name} className="flex items-start gap-3 px-4 py-3 text-sm">
              {c.available ? <Check className="mt-0.5 size-4 shrink-0 text-ok" aria-label="available" />
                : c.required ? <X className="mt-0.5 size-4 shrink-0 text-critical" aria-label="missing" /> : <Minus className="mt-0.5 size-4 shrink-0 text-muted" aria-label="not available" />}
              <span><span className="font-medium">{NAMES[c.name] ?? c.name}</span><span className="block text-muted">{c.detail}</span></span>
            </li>
          ))}</ul>
          {capabilities && <p className="border-t border-line px-4 py-3 text-xs text-muted">Version {capabilities.version}, {capabilities.platform}</p>}
        </Panel>
        <div className="space-y-5">
          <Panel title="Know the limits"><ul className="list-disc space-y-2 py-4 ps-9 pe-4 text-sm">
            <li>No detector finds everything. Always look at the result before you share it.</li>
            <li>A value with no visible context, such as an unlabelled code name, cannot be recognised as confidential. Add it to a custom policy.</li>
            <li>Confidence figures are weights of rules or raw model scores. They are not probabilities.</li>
            <li>Sound is not analysed. PDF and Word files are not supported.</li>
            <li>A policy is not a legal compliance certificate.</li>
          </ul></Panel>
          <Panel title="Privacy of this application"><p className="p-4 text-sm text-muted">The engine listens on this computer only, makes no external connection during an analysis, has no telemetry, and never writes a detected value to a log, a report or its database. The optional language model is reached through Ollama on this computer, and its cloud models are refused.</p></Panel>
        </div>
      </div>
    </>
  );
}
