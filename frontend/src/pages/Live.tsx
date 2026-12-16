import { ExternalLink, MonitorPlay, OctagonX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, Notice, PageHeader, Panel, PolicyPicker, Select } from "../components/ui";
import { ProtectedView, type ProtectedViewHandle } from "../features/live/ProtectedView";
import { CHANNEL, LiveSession, type ChannelMessage, type LiveStats } from "../features/live/session";
import { useApp } from "../hooks/app";
import { message } from "../services/api";

export function Live() {
  const { t, prefs } = useApp();
  const view = useRef<ProtectedViewHandle>(null);
  const session = useRef<LiveSession | null>(null);
  const channel = useRef<BroadcastChannel | null>(null);
  const mounted = useRef(true);
  const [active, setActive] = useState(false);
  const [stats, setStats] = useState<LiveStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [side, setSide] = useState(1600);

  useEffect(() => {
    const c = new BroadcastChannel(CHANNEL);
    channel.current = c;
    mounted.current = true;
    return () => {
      mounted.current = false;
      session.current?.stop(null);
      c.close();
      channel.current = null;
    };
  }, []);

  const start = async () => {
    setError(null);
    setStats(null);
    let stream: MediaStream;
    try {
      // The browser shows its own picker: nothing can be captured without this explicit choice.
      stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 15 }, audio: false });
    } catch (e) {
      setError(e instanceof DOMException && e.name === "NotAllowedError" ? "No window was chosen, so nothing is captured." : message(e));
      return;
    }
    if (!mounted.current) {
      stream.getTracks().forEach((track) => track.stop()); // the page was left while the picker was open
      return;
    }
    const send = (m: ChannelMessage) => channel.current?.postMessage(m);
    const live = new LiveSession(stream, {
      onFrame: (frame) => { view.current?.show(frame); send({ type: "frame", frame }); },
      onShield: (reason) => { view.current?.shield(reason); send({ type: "shield" }); },
      onStats: setStats,
      onEnd: (e) => { setActive(false); setError(e); session.current = null; },
    }, side);
    session.current = live;
    setActive(true);
    try {
      await live.start(prefs.policy);
    } catch (e) {
      live.stop(message(e));
    }
  };

  const cells: [string, string][] = stats ? [
    ["Pictures per second", stats.fps.toFixed(1)], ["Delay", `${(stats.latency / 1000).toFixed(2)} s`],
    ["Analysis", stats.reused ? "unchanged" : `${(stats.analysis / 1000).toFixed(2)} s`],
    ["Areas masked", String(stats.masked)], ["Pictures shown", String(stats.shown)], ["Pictures refused", String(stats.refused)],
  ] : [];

  return (
    <>
      <PageHeader title={t("live.title")} lead={t("live.lead")} badge={t("common.experimental")}>
        <PolicyPicker disabled={active} modes={false} />
        <Select label="Max size" value={side} disabled={active} onChange={(e) => setSide(Number(e.target.value))}>
          <option value={1280}>1280 px, faster</option><option value={1600}>1600 px</option><option value={2560}>2560 px, small text</option>
        </Select>
        {active ? <Button variant="danger" icon={<OctagonX className="size-4" />} onClick={() => session.current?.stop(null)}>{t("live.stop")}</Button>
          : <Button variant="primary" icon={<MonitorPlay className="size-4" />} onClick={() => void start()}>{t("live.start")}</Button>}
      </PageHeader>
      {error && <div className="mb-4"><Notice kind="warn">{error}</Notice></div>}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Panel title="Protected view" className="self-start overflow-hidden"
          action={<Button variant="ghost" icon={<ExternalLink className="size-4" />} onClick={() => window.open("#/protected-window", "privacy-mirror-protected", "popup,width=1280,height=760")}>{t("live.popup")}</Button>}>
          <ProtectedView ref={view} className="aspect-video" />
        </Panel>
        <div className="space-y-4">
          {cells.length > 0 && (
            <Panel title="Measured now"><dl className="grid grid-cols-2 gap-x-4 gap-y-3 p-4" data-testid="live-stats">
              {cells.map(([k, x]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="text-lg font-semibold tabular-nums">{x}</dd></div>)}
            </dl></Panel>
          )}
          <Panel title="How to use it" className="text-sm">
            <ol className="list-decimal space-y-2 py-4 ps-9 pe-4 marker:text-muted">
              <li>Open the protected window.</li>
              <li>Choose the window you want to present. Do not capture the protected window itself.</li>
              <li>In Teams, Zoom, Meet or OBS, share the protected window, never the original one.</li>
            </ol>
          </Panel>
          <Panel title="Limits" className="text-sm">
            <ul className="list-disc space-y-2 py-4 ps-9 pe-4 text-muted">
              <li>Made for slides, documents and code. A new scene takes one to three seconds to appear, so video and fast scrolling are not fluid.</li>
              <li>Only a picture that was analysed and rewritten is shown. If the engine fails or is too slow, the view is covered.</li>
              <li>A value that the detectors do not recognise is shown. Sound is never captured.</li>
              <li>It cannot protect a window you share directly from another application.</li>
            </ul>
          </Panel>
        </div>
      </div>
    </>
  );
}
