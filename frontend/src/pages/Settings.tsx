import { Button, Notice, PageHeader, Panel, PolicyPicker, Select } from "../components/ui";
import { useState } from "react";
import { SetupPanels } from "../features/setup/SetupPanels";
import { LANGUAGES, useApp, type Language } from "../hooks/app";
import { api, message } from "../services/api";

export function Settings() {
  const { t, prefs, setPrefs } = useApp();
  const [note, setNote] = useState<{ kind: "info" | "error"; text: string } | null>(null);
  const clear = () => void api.clearStats().then(() => setNote({ kind: "info", text: "Counters cleared." }), (e: unknown) => setNote({ kind: "error", text: message(e) }));
  return (
    <>
      <PageHeader title={t("settings.title")} />
      <div className="max-w-2xl space-y-5">
        <SetupPanels />
        <Panel title={t("settings.theme")}><div className="flex gap-2 p-4">{(["dark", "light"] as const).map((x) => (
          <Button key={x} aria-pressed={prefs.theme === x} variant={prefs.theme === x ? "primary" : "secondary"} onClick={() => setPrefs({ theme: x })}>{t(`theme.${x}`)}</Button>
        ))}</div></Panel>
        <Panel title={t("settings.language")}><div className="space-y-2 p-4">
          <Select label={t("settings.language")} value={prefs.language} onChange={(e) => setPrefs({ language: e.target.value as Language })}>
            {Object.entries(LANGUAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <p className="text-xs text-muted">French, German and Arabic cover the navigation and the main journey. Detailed explanations stay in English.</p>
        </div></Panel>
        <Panel title="Default analysis"><div className="flex flex-wrap gap-3 p-4"><PolicyPicker /></div></Panel>
        <Panel title="Data on this computer"><div className="space-y-3 p-4 text-sm text-muted">
          <p>Pictures and texts are processed in memory and are not saved. Videos need a temporary folder, deleted when you close them, when you cancel, or after 30 minutes. Custom policies and counters without content are kept.</p>
          <Button onClick={clear}>Clear counters</Button>
          {note && <Notice kind={note.kind}>{note.text}</Notice>}
        </div></Panel>
      </div>
    </>
  );
}
