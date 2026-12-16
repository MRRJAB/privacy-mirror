import { useEffect, useRef } from "react";
import { ProtectedView, type ProtectedViewHandle } from "../features/live/ProtectedView";
import { CHANNEL, STALE_MS, type ChannelMessage } from "../features/live/session";

/** The window to share or to capture with OBS. It covers itself if the main page goes away. */
export function ProtectedWindow() {
  const view = useRef<ProtectedViewHandle>(null);
  useEffect(() => {
    document.title = "Privacy Mirror, protected view";
    const channel = new BroadcastChannel(CHANNEL);
    let watchdog = 0;
    channel.onmessage = (e: MessageEvent<ChannelMessage>) => {
      window.clearTimeout(watchdog);
      if (e.data.type === "frame") {
        view.current?.show(e.data.frame);
        watchdog = window.setTimeout(() => view.current?.shield("No verified picture"), STALE_MS);
      } else view.current?.shield("Protected view is paused");
    };
    return () => {
      window.clearTimeout(watchdog);
      channel.close();
    };
  }, []);
  return <ProtectedView ref={view} className="h-dvh w-dvw" />;
}
