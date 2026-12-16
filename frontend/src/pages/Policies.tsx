import { Copy, Download, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button, Notice, PageHeader, Panel, SeverityMark, categoryName } from "../components/ui";
import { useApp } from "../hooks/app";
import { api, download, message } from "../services/api";
import { SEVERITIES, severityRank, type Category, type Policy, type Severity } from "../types";

const CATEGORIES: Category[] = [
  "PASSWORD", "API_KEY", "ACCESS_TOKEN", "JWT", "PRIVATE_KEY", "CONNECTION_STRING", "SECRET_URL", "SESSION_ID", "INTERNAL_HOST", "CREDIT_CARD", "IBAN", "BANK_ACCOUNT", "BIC",
  "SALARY", "FINANCIAL_AMOUNT", "PERSON_NAME", "EMAIL", "PHONE", "ADDRESS", "DATE_OF_BIRTH", "ID_NUMBER", "PERSONAL_DETAIL", "MEDICAL", "REFERENCE", "CLIENT_NAME", "PROJECT_NAME", "CONFIDENTIAL_MARKING",
  "CUSTOM_KEYWORD", "FACE", "LICENSE_PLATE", "QR_CODE", "BARCODE",
];
const COUNTRIES = ["TN", "FR", "DE", "US"] as const;
const FIELD = "mt-1 block w-full rounded-lg border border-line bg-raised px-3 py-2 placeholder:text-muted";
const slug = (name: string) => name.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "policy";
const lines = (text: string) => [...new Set(text.split("\n").map((l) => l.trim()).filter(Boolean))];

export function Policies() {
  const { t, policies, prefs, setPrefs, refresh } = useApp();
  const [draft, setDraft] = useState<{ policy: Policy; keywords: string; domains: string; labels: string; identifiers: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);

  const edit = (p: Policy, copy: boolean) => setDraft({
    policy: copy ? { ...p, id: "", name: `${p.name} (custom)`.slice(0, 60), builtin: false } : p,
    keywords: (p.keywords ?? []).join("\n"), domains: (p.internal_domains ?? []).join("\n"),
    labels: (p.labels ?? []).join("\n"), identifiers: (p.identifiers ?? []).join("\n"),
  });
  const attempt = async (work: () => Promise<unknown>) => {
    setError(null);
    try {
      await work();
      await refresh();
    } catch (e) {
      setError(message(e));
    }
  };
  const freeId = (base: string) => {
    let id = base;
    for (let n = 2; policies.some((p) => p.id === id); n++) id = `${base}-${n}`;
    return id;
  };
  const save = () => draft && attempt(async () => {
    const id = draft.policy.id || freeId(slug(draft.policy.name));
    const saved = await api.savePolicy({ ...draft.policy, id, keywords: lines(draft.keywords), internal_domains: lines(draft.domains),
      labels: lines(draft.labels), identifiers: lines(draft.identifiers) });
    setPrefs({ policy: saved.id });
    setDraft(null);
  });
  const load = (f: File) => attempt(async () => {
    let policy: Policy;
    try {
      policy = JSON.parse(await f.text()) as Policy; // the backend validates every field
    } catch {
      throw new Error("This file is not a policy: it is not valid JSON.");
    }
    await api.savePolicy({ ...policy, builtin: false, id: freeId(slug(String(policy.id))) });
  });
  const set = (p: Partial<Policy>) => setDraft((d) => d && { ...d, policy: { ...d.policy, ...p } });

  return (
    <>
      <PageHeader title={t("policies.title")} lead="A policy decides which findings matter most. It expresses your priorities and is not a compliance certification.">
        <Button icon={<Upload className="size-4" />} onClick={() => file.current?.click()}>Import JSON</Button>
        <input ref={file} type="file" accept="application/json,.json" className="hidden" aria-label="Import a policy"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) void load(f); e.target.value = ""; }} />
      </PageHeader>
      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <Panel>
          <ul className="divide-y divide-line">{policies.map((p) => {
            const top = Object.entries(p.severities ?? {}).filter(([, s]) => severityRank(s) >= 3).map(([c]) => categoryName(c));
            return (
              <li key={p.id} className="p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <label className="flex min-w-0 flex-1 items-center gap-3 font-medium">
                    <input type="radio" name="policy" checked={prefs.policy === p.id} onChange={() => setPrefs({ policy: p.id })} className="size-4 accent-(--accent)" />
                    <span className="truncate">{p.name}</span>
                    {!p.builtin && <span className="rounded border border-line px-1.5 text-xs font-normal text-muted">custom</span>}
                  </label>
                  {!p.builtin && <Button variant="ghost" onClick={() => edit(p, false)}>Edit</Button>}
                  <Button variant="ghost" icon={<Copy className="size-4" />} onClick={() => edit(p, true)}>Customise</Button>
                  <Button variant="ghost" aria-label={`Export ${p.name}`} onClick={() => download(new Blob([JSON.stringify(p, null, 2)], { type: "application/json" }), `${p.id}.policy.json`)}><Download className="size-4" /></Button>
                  {!p.builtin && <Button variant="ghost" aria-label={`Delete ${p.name}`} onClick={() => void attempt(() => api.deletePolicy(p.id))}><Trash2 className="size-4" /></Button>}
                </div>
                <p className="mt-1 ps-7 text-sm text-muted">{p.description}</p>
                {top.length > 0 && <p className="mt-1 ps-7 text-xs text-muted">Raised to high or critical: {top.join(", ")}</p>}
              </li>
            );
          })}</ul>
        </Panel>
        {draft ? (
          <Panel title={draft.policy.id ? "Edit policy" : "New policy"}>
            <form className="space-y-4 p-4" onSubmit={(e) => { e.preventDefault(); void save(); }}>
              <label className="block text-sm">Name<input required maxLength={60} value={draft.policy.name} onChange={(e) => set({ name: e.target.value })} className={FIELD} /></label>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-sm">Confidential words, one per line
                  <textarea rows={4} value={draft.keywords} onChange={(e) => setDraft({ ...draft, keywords: e.target.value })} placeholder="Project Bluebird" className={FIELD} /></label>
                <label className="block text-sm">Internal domains, one per line
                  <textarea rows={4} value={draft.domains} onChange={(e) => setDraft({ ...draft, domains: e.target.value })} placeholder="intranet.example.com" className={FIELD} /></label>
                <label className="block text-sm">{t("options.labels")}, one per line
                  <textarea rows={3} value={draft.labels} onChange={(e) => setDraft({ ...draft, labels: e.target.value })} placeholder="Badge no." className={FIELD} />
                  <span className="text-xs text-muted">{t("options.labels_hint")}</span></label>
                <label className="block text-sm">{t("options.identifiers")}, one per line
                  <textarea rows={3} value={draft.identifiers} onChange={(e) => setDraft({ ...draft, identifiers: e.target.value })} placeholder="EMP-####" className={FIELD} />
                  <span className="text-xs text-muted">{t("options.identifiers_hint")}</span></label>
                <fieldset className="text-sm sm:col-span-2">
                  <legend>{t("options.countries")}</legend>
                  <div className="mt-1 flex flex-wrap gap-4">{COUNTRIES.map((c) => {
                    const chosen = draft.policy.countries ?? [];
                    return <label key={c} className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-(--accent)" checked={!chosen.length || chosen.includes(c)}
                      onChange={(e) => {
                        const next = e.target.checked ? [...chosen, c] : (chosen.length ? chosen : COUNTRIES).filter((x) => x !== c);
                        set({ countries: next.length === COUNTRIES.length ? [] : next });
                      }} />{t(`country.${c}`)}</label>;
                  })}</div>
                </fieldset>
              </div>
              <fieldset>
                <legend className="mb-2 text-sm">Priority of each category</legend>
                <ul className="max-h-96 divide-y divide-line overflow-y-auto rounded-lg border border-line">{CATEGORIES.map((c) => {
                  const disabled = draft.policy.disabled_categories ?? [];
                  const off = disabled.includes(c);
                  const value = draft.policy.severities?.[c];
                  return (
                    <li key={c} className="flex items-center gap-3 px-3 py-1.5 text-sm">
                      <label className="flex flex-1 items-center gap-2.5">
                        <input type="checkbox" className="size-4 accent-(--accent)" checked={!off} onChange={() => set({ disabled_categories: off ? disabled.filter((x) => x !== c) : [...disabled, c] })} />{categoryName(c)}
                      </label>
                      {value && !off && <SeverityMark severity={value} label={false} />}
                      <select aria-label={`Priority of ${categoryName(c)}`} disabled={off} value={value ?? ""} className="rounded-md border border-line bg-raised px-2 py-1 disabled:opacity-40"
                        onChange={(e) => {
                          const others = Object.fromEntries(Object.entries(draft.policy.severities ?? {}).filter(([k]) => k !== c));
                          set({ severities: e.target.value ? { ...others, [c]: e.target.value as Severity } : others });
                        }}>
                        <option value="">Default</option>{SEVERITIES.map((s) => <option key={s} value={s}>{t(`severity.${s}`)}</option>)}
                      </select>
                    </li>
                  );
                })}</ul>
                <p className="mt-2 text-xs text-muted">A category that is switched off is not reported at all.</p>
              </fieldset>
              <div className="flex justify-end gap-2"><Button onClick={() => setDraft(null)}>{t("common.cancel")}</Button><Button type="submit" variant="primary">Save policy</Button></div>
            </form>
          </Panel>
        ) : <Notice>Choose the policy used by every page, or customise one to add your own confidential words and internal domains. Custom policies stay on this computer. They contain your words in clear text, so treat an exported policy as confidential.</Notice>}
      </div>
    </>
  );
}
