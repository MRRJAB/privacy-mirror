import { lazy, Suspense, type ComponentType } from "react";
import { Shell } from "./components/Shell";
import { useRoute } from "./hooks/useRoute";
import { About } from "./pages/About";
import { Firewall } from "./pages/Firewall";
import { Live } from "./pages/Live";
import { Overview } from "./pages/Overview";
import { Policies } from "./pages/Policies";
import { ProtectedWindow } from "./pages/ProtectedWindow";
import { Screenshot } from "./pages/Screenshot";
import { Settings } from "./pages/Settings";
import { Video } from "./pages/Video";

const Analytics = lazy(() => import("./pages/Analytics"));
const PAGES: Record<string, ComponentType> = {
  overview: Overview, screenshot: Screenshot, video: Video, live: Live, firewall: Firewall, policies: Policies, analytics: Analytics,
  settings: Settings, about: About,
};

export function App() {
  const route = useRoute();
  if (route === "protected-window") return <ProtectedWindow />;
  const Page = PAGES[route] ?? Overview;
  return <Shell route={route in PAGES ? route : "overview"}><Suspense fallback={<p className="text-muted">Loading…</p>}><Page /></Suspense></Shell>;
}
