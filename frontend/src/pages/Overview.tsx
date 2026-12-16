import { ArrowRight, BrainCircuit, Film, MonitorPlay, ScanSearch } from "lucide-react";
import { Logo } from "../components/Shell";
import { Notice } from "../components/ui";
import { useApp } from "../hooks/app";

const TOOLS = [
  ["screenshot", ScanSearch, "Check a picture, mask what it reveals, and export a clean copy."],
  ["firewall", BrainCircuit, "Replace names, accounts and keys with placeholders before you paste a prompt."],
  ["video", Film, "Check every frame of a recording and rewrite it without the sensitive areas."],
  ["live", MonitorPlay, "Present a protected copy of a window, covered as soon as anything is in doubt."],
] as const;

export function Overview() {
  const { t, online, capabilities } = useApp();
  const missing = capabilities?.capabilities.filter((c) => !c.available && c.name !== "llm") ?? [];
  return (
    <div className="mx-auto max-w-5xl">
      <section className="grid items-center gap-10 py-8 md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:py-14">
        <div>
          <Logo className="size-11" />
          <h1 className="mt-5 text-4xl font-semibold tracking-tight sm:text-5xl">{t("brand.tagline")}</h1>
          <p className="mt-4 max-w-lg text-lg text-muted">Your screenshot knows more about you than you think. Privacy Mirror finds keys, accounts, names and faces, and masks them before you share the file.</p>
          <a href="#/screenshot" className="mt-7 inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-5 font-medium text-on-accent hover:brightness-110">Check a screenshot<ArrowRight className="size-4 rtl:rotate-180" aria-hidden /></a>
        </div>
        <Mirror />
      </section>
      {online === false && <div className="mb-5"><Notice kind="error">The local engine does not answer. Start it with the start script and this page reconnects by itself.</Notice></div>}
      {missing.length > 0 && <div className="mb-5"><Notice kind="warn">Some detectors are not installed ({missing.map((m) => m.name).join(", ")}), so results are incomplete. Open <a className="underline" href="#/settings">{t("nav.settings")}</a> to add them.</Notice></div>}
      <ul className="grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2">{TOOLS.map(([id, Icon, text]) => (
        <li key={id} className="bg-surface"><a href={`#/${id}`} className="flex h-full items-start gap-4 p-5 hover:bg-raised">
          <Icon className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden />
          <span><span className="font-semibold">{t(`nav.${id}`)}{id === "live" && <span className="ms-2 text-xs font-medium text-medium">{t("common.experimental")}</span>}</span><span className="mt-1 block text-sm text-muted">{text}</span></span>
        </a></li>
      ))}</ul>
    </div>
  );
}

/** The same lines on both sides of the mirror: readable on one, masked on the other. */
function Mirror() {
  const rows = ["DB_PASSWORD=Orchid#48", "IBAN FR76 3000 6000", "sarah@example.com", "deploy: thursday"];
  return (
    <div dir="ltr" aria-hidden className="grid grid-cols-2 overflow-hidden rounded-xl border border-line bg-surface font-mono text-xs">
      <div className="overflow-hidden border-r-2 border-accent py-4 ps-4 whitespace-nowrap">{rows.map((r) => <p key={r} className="flex h-10 items-center">{r}</p>)}</div>
      <div className="py-4 ps-4">{rows.map((r, i) => <p key={r} className="flex h-10 items-center whitespace-nowrap">{i < 3 ? <span className="h-4 rounded-sm bg-ink" style={{ width: `${[74, 82, 68][i]}%` }} /> : r}</p>)}</div>
    </div>
  );
}
