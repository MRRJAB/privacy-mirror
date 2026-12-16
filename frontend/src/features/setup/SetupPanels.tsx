import { Check, Download, Power } from "lucide-react";
import { useEffect, useState } from "react";
import { Button, Notice, Panel, Progress } from "../../components/ui";
import { useApp } from "../../hooks/app";
import { api, message } from "../../services/api";
import type { Setup } from "../../types";

/** Optional downloads, each started by its own button, and the end of the packaged application. */
export function SetupPanels() {
  const { refresh } = useApp();
  const [setup, setSetup] = useState<Setup | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stopped, setStopped] = useState(false);
  const busy = setup?.components.some((c) => c.state === "downloading") ?? false;

  useEffect(() => {
    let live = true;
    const load = () => api.setup().then((s) => live && setSetup(s), (e: unknown) => live && setError(message(e)));
    void load();
    if (!busy) return () => { live = false; };
    const timer = setInterval(() => void load(), 700);
    return () => {
      live = false;
      clearInterval(timer);
      void refresh(); // a download ended: the new detector becomes available
    };
  }, [busy, refresh]);

  const install = (id: string) => void api.install(id).then(setSetup, (e: unknown) => setError(message(e)));
  const quit = () => void api.quit().then(() => setStopped(true), (e: unknown) => setError(message(e)));

  if (stopped) return <Notice>Privacy Mirror has stopped. You can close this tab.</Notice>;
  return (
    <>
      {error && <Notice kind="error">{error}</Notice>}
      {setup && (
        <Panel title="Optional parts">
          <p className="px-4 pt-4 text-sm text-muted">Nothing is downloaded until you press a button. The file is checked, and nothing about you or your files is sent. Afterwards, Privacy Mirror works offline.</p>
          <ul className="divide-y divide-line">
            {setup.components.map((c) => (
              <li key={c.id} data-testid={`component-${c.id}`} className="space-y-2 px-4 py-3.5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 flex-1 basis-64">
                    <p className="text-sm font-medium">{c.title}</p>
                    <p className="text-xs text-muted">{c.purpose} {c.size_mb} MB from {c.source}, licence {c.licence}.</p>
                  </div>
                  {c.installed ? <span className="flex items-center gap-1.5 text-sm text-ok"><Check className="size-4" aria-hidden />Installed</span>
                    : c.state !== "downloading" && <Button icon={<Download className="size-4" />} onClick={() => install(c.id)}>Download</Button>}
                </div>
                {c.state === "downloading" && <Progress value={c.progress} label="Downloading" />}
                {c.error && <Notice kind="error">{c.error}</Notice>}
              </li>
            ))}
          </ul>
        </Panel>
      )}
      {setup?.packaged && (
        <Panel title="Stop Privacy Mirror">
          <div className="flex flex-wrap items-center justify-between gap-3 p-4">
            <p className="min-w-0 flex-1 basis-64 text-sm text-muted">Closing this tab leaves the local engine running for an hour. This button stops it now.</p>
            <Button icon={<Power className="size-4" />} onClick={quit}>Quit</Button>
          </div>
        </Panel>
      )}
    </>
  );
}
