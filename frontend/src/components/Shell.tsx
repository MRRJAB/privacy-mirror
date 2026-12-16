import { BarChart3, BrainCircuit, Film, Info, LayoutDashboard, Menu, MonitorPlay, ScanSearch, Settings, ShieldCheck, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useApp } from "../hooks/app";

export const ROUTES = [
  ["overview", LayoutDashboard], ["screenshot", ScanSearch], ["video", Film], ["live", MonitorPlay], ["firewall", BrainCircuit],
  ["policies", ShieldCheck], ["analytics", BarChart3], ["settings", Settings], ["about", Info],
] as const;

export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={className} aria-hidden>
      <path d="M16 4v24" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" />
      <path d="M11.5 9.5h-6M11.5 16h-8M11.5 22.5h-4.5" stroke="var(--cyan)" strokeWidth="2.6" strokeLinecap="round" />
      <rect x="20.500" y="7.700" width="7.300" height="3.600" rx="1" fill="var(--ink)" />
      <rect x="20.500" y="14.200" width="9.300" height="3.600" rx="1" fill="var(--ink)" />
      <rect x="20.500" y="20.700" width="5.800" height="3.600" rx="1" fill="var(--ink)" />
    </svg>
  );
}

export function Shell({ route, children }: { route: string; children: ReactNode }) {
  const { t, online } = useApp();
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
      <a href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}
        className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-4 focus:py-2 focus:text-on-accent">{t("nav.skip")}</a>
      <aside className="border-line bg-surface max-lg:sticky max-lg:top-0 max-lg:z-30 max-lg:border-b lg:sticky lg:top-0 lg:h-dvh lg:border-e">
        <div className="flex h-full flex-col">
          <div className="flex items-center gap-2.5 px-4 py-3.5 lg:py-5">
            <Logo />
            <span className="font-semibold tracking-tight">Privacy Mirror</span>
            <button type="button" className="ms-auto inline-grid size-9 place-items-center rounded-lg text-muted hover:bg-raised lg:hidden"
              aria-expanded={open} aria-controls="navigation" aria-label={t("nav.menu")} onClick={() => setOpen(!open)}>
              {open ? <X className="size-5" /> : <Menu className="size-5" />}
            </button>
          </div>
          <nav id="navigation" aria-label={t("nav.menu")} className={`${open ? "" : "max-lg:hidden"} flex-1 overflow-y-auto px-2.5 pb-3`}>
            <ul className="space-y-0.5">
              {ROUTES.map(([id, Icon]) => (
                <li key={id}>
                  <a href={`#/${id}`} aria-current={route === id ? "page" : undefined} onClick={() => setOpen(false)}
                    className={`flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm transition ${route === id ? "bg-raised font-medium text-ink" : "text-muted hover:text-ink"}`}>
                    <Icon className={`size-4.5 shrink-0 ${route === id ? "text-accent" : ""}`} aria-hidden />
                    {t(`nav.${id}`)}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <p role="status" className="flex items-center gap-2 border-t border-line px-5 py-3.5 text-xs text-muted max-lg:hidden">
            <span className={`size-2 rounded-full ${online === false ? "bg-critical" : online ? "bg-ok" : "bg-muted"}`} aria-hidden />
            {online === false ? t("local.offline") : t("local.badge")}
          </p>
        </div>
      </aside>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1500px] px-4 py-6 outline-none sm:px-7 lg:py-8">{children}</main>
    </div>
  );
}
