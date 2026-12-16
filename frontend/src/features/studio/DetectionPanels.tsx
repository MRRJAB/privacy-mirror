import { Check, ScanText } from "lucide-react";
import { useState } from "react";
import { Button, Notice, Panel, Select } from "../../components/ui";
import { useApp } from "../../hooks/app";
import type { Key } from "../../i18n/en";
import { api, message } from "../../services/api";
import type { Detection, ImageAnalysis, Schemas } from "../../types";

export type Options = Schemas["DetectionOptions"];
export const NO_OPTIONS: Options = { script: "auto", countries: [], keywords: [], labels: [], identifiers: [] };
const COUNTRIES = { TN: "country.TN", FR: "country.FR", DE: "country.DE", US: "country.US" } as const;
const lines = (text: string, min: number) => [...new Set(text.split("\n").map((l) => l.trim()).filter((l) => l.length >= min))];

/** What the user adds to the policy for this session. Kept in memory only: these words can be confidential. */
export function DetectionPanel({ options, onChange, disabled }: { options: Options; onChange: (o: Options) => void; disabled: boolean }) {
  const { t } = useApp();
  const [text, setText] = useState({ keywords: "", labels: "", identifiers: "" });
  const countries = options.countries ?? [];
  const area = (key: keyof typeof text, placeholder: string) => (
    <label className="block text-sm">{t(`options.${key}`)}
      <textarea rows={3} value={text[key]} placeholder={placeholder} disabled={disabled} spellCheck={false} data-testid={`options-${key}`}
        onChange={(e) => {
          setText({ ...text, [key]: e.target.value });
          const list = lines(e.target.value, key === "identifiers" ? 3 : 2);
          onChange({ ...options, [key]: key === "identifiers" ? list.filter((m) => /[#@*]/.test(m)) : list });
        }}
        className="mt-1 block w-full rounded-lg border border-line bg-raised px-3 py-2 placeholder:text-muted" />
      <span className="mt-1 block text-xs text-muted">{t(`options.${key}_hint`)}</span>
    </label>
  );
  return (
    <Panel className="mb-4">
      <details data-testid="options">
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium">{t("options.title")}</summary>
        <div className="space-y-4 border-t border-line p-4">
          <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
            <Select label={t("options.script")} value={options.script} disabled={disabled} onChange={(e) => onChange({ ...options, script: e.target.value as NonNullable<Options["script"]> })}>
              {(["auto", "latin", "arabic"] as const).map((s) => <option key={s} value={s}>{t(`script.${s}`)}</option>)}
            </Select>
            <fieldset className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
              <legend className="float-left me-4 text-muted">{t("options.countries")}</legend>
              {(Object.keys(COUNTRIES) as (keyof typeof COUNTRIES)[]).map((c) => (
                <label key={c} className="flex items-center gap-2">
                  <input type="checkbox" className="size-4 accent-(--accent)" disabled={disabled} checked={countries.length === 0 || countries.includes(c)}
                    onChange={(e) => {
                      const all = Object.keys(COUNTRIES) as (keyof typeof COUNTRIES)[];
                      const next = e.target.checked ? [...countries, c] : (countries.length ? countries : all).filter((x) => x !== c);
                      onChange({ ...options, countries: next.length === all.length ? [] : next });
                    }} />{t(COUNTRIES[c])}
                </label>
              ))}
            </fieldset>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {area("keywords", "Project Bluebird")}{area("labels", "Badge no.")}{area("identifiers", "EMP-####")}
          </div>
        </div>
      </details>
    </Panel>
  );
}

/** Reasons not to trust the result, with findings or without. */
export function Limits({ analysis }: { analysis: ImageAnalysis }) {
  const { t } = useApp();
  const limits = analysis.limits ?? [];
  const warnings = analysis.warnings ?? [];
  if (!limits.length && !warnings.length) return null;
  return (
    <div data-testid="limits"><Notice kind="warn">
      <ul className="space-y-1">{limits.map((l) => <li key={l}>{t(`limit.${l}`)}</li>)}{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
      <p className="mt-1 text-muted">{t("limit.advice")}</p>
    </Notice></div>
  );
}

const PROOF: Record<Detection["confidence_kind"], Key> = { checksum: "proof.checksum", pattern: "proof.pattern", context: "proof.context", model: "proof.model", user: "proof.user" };
/** Where the finding comes from, and how sure it is. Words, not a percentage: the number is not a probability. */
export function Certainty({ detection: d }: { detection: Detection }) {
  const { t } = useApp();
  const level = d.confidence >= 0.85 ? "high" : d.confidence >= 0.65 ? "medium" : "low";
  return <span className="text-xs text-muted">{t(PROOF[d.confidence_kind])} · {t(`sure.${level}`)}</span>;
}

/** The text that the OCR read, on request. It stays on this page. */
export function ReadingPanel({ file, analysis, script }: { file: Blob; analysis: ImageAnalysis; script: Options["script"] }) {
  const { t } = useApp();
  const [read, setRead] = useState<Schemas["ExtractedText"] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const reading = analysis.reading;
  const show = async () => {
    setBusy(true);
    setError(null);
    try {
      setRead(await api.extractText(file, script));
    } catch (e) {
      setError(message(e));
    }
    setBusy(false);
  };
  return (
    <details className="px-4 py-3" data-testid="reading">
      <summary className="font-medium">{t("reading.title")} <span className="text-muted">({reading?.lines ?? 0})</span></summary>
      <p className="mt-2 text-xs text-muted">{t("reading.note")}</p>
      {!!reading?.unread && <p className="mt-2 text-xs text-medium">{t("reading.unread")} {reading.unread}</p>}
      {error && <p className="mt-2 text-xs text-critical">{error}</p>}
      {read ? (
        <ul className="mt-2 max-h-72 space-y-1 overflow-auto font-mono text-xs" data-testid="reading-lines">
          {(read.items ?? []).map((line, i) => (
            <li key={i} className="flex items-start gap-2">
              {line.confidence < 0.75 ? <span className="shrink-0 font-sans text-medium">{t("reading.doubtful")}</span> : <Check className="mt-0.5 size-3 shrink-0 text-muted" aria-hidden />}
              <bdi className="break-all whitespace-pre-wrap">{line.text}</bdi>
            </li>
          ))}
          {read.items?.length === 0 && <li className="font-sans text-muted">{t("limit.no_text")}</li>}
        </ul>
      ) : <Button className="mt-2" icon={<ScanText className="size-4" />} disabled={busy} onClick={() => void show()}>{t("reading.show")}</Button>}
    </details>
  );
}
